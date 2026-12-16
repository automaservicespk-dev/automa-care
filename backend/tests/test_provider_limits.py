import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from app.assistant_store import AssistantStore, QuotaExceeded
from app.main import create_app
from app.profile_vault import ProfileVault
from app.providers import ProviderSettings


class ProviderLimitTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "care.db"
        self.env = patch.dict(os.environ, {"AUTOMA_CARE_MA_PROVIDER": "local-template",
                                           "AUTOMA_CARE_MA_DAILY_LIMIT": "3"})
        self.env.start()
        self.derive = patch("app.profile_vault.derive", return_value=b"x" * 32)
        self.derive.start()
        self.vault = ProfileVault(self.path)
        self.vault.register("synthetic_test", "synthetic passphrase")
        self.token = self.vault.login("synthetic_test", "synthetic passphrase")
        self.profile = self.vault.create_profile(self.token, {"label": "synthetic_test"}, "synthetic-profile-v1")["id"]
        self.store = AssistantStore(self.vault)
        self.thread = self.store.create_thread(self.token, self.profile, "synthetic_thread", "general")["id"]

    def tearDown(self):
        self.derive.stop()
        self.env.stop()
        self.temp.cleanup()

    def test_limits_are_atomic_persistent_and_reset_on_utc_day(self):
        def send(_):
            try:
                self.store.reply(self.token, self.profile, self.thread, "Synthetic: sample question")
                return True
            except QuotaExceeded:
                return False
        with patch("app.assistant_store.utc_day", return_value="2026-12-15"):
            with ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(sum(pool.map(send, range(8))), 3)
            self.assertEqual(len(self.store.messages(self.token, self.profile, self.thread)), 6)
            self.assertEqual(self.store.usage(self.token, self.profile)["used"], 3)
            vault = ProfileVault(self.path)
            token = vault.login("synthetic_test", "synthetic passphrase")
            restarted = AssistantStore(vault)
            with self.assertRaises(QuotaExceeded):
                restarted.reply(token, self.profile, self.thread, "Synthetic: another question")
        with patch("app.assistant_store.utc_day", return_value="2026-12-16"):
            self.assertEqual(restarted.usage(token, self.profile)["used"], 0)
            restarted.reply(token, self.profile, self.thread, "Synthetic: next day")
            self.assertEqual(restarted.usage(token, self.profile)["used"], 1)

    def test_http_limit_and_usage(self):
        app = create_app(vault=self.vault)
        base = f"/local/profiles/{self.profile}/ma"
        async def run():
            transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 5000))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1",
                                         headers={"Authorization": "Bearer " + self.token}) as client:
                for _ in range(3):
                    response = await client.post(base + f"/threads/{self.thread}/messages",
                                                 json={"text": "Synthetic: sample question", "synthetic_only": True})
                    self.assertEqual(response.status_code, 201)
                denied = await client.post(base + f"/threads/{self.thread}/messages",
                                           json={"text": "Synthetic: sample question", "synthetic_only": True})
                self.assertEqual(denied.status_code, 429)
                usage = await client.get(base + "/usage")
                self.assertEqual(usage.json()["used"], 3)
                self.assertEqual(usage.json()["provider"], "local-template")
        asyncio.run(run())

    def test_unapproved_provider_and_invalid_limits_fail_closed(self):
        for key, value in (("AUTOMA_CARE_MA_PROVIDER", "hosted"), ("AUTOMA_CARE_MA_DAILY_LIMIT", "0"),
                           ("AUTOMA_CARE_MA_DAILY_LIMIT", "1001"), ("AUTOMA_CARE_MA_DAILY_LIMIT", "abc")):
            with self.subTest(key=key, value=value), patch.dict(os.environ, {key: value}):
                with self.assertRaises(ValueError):
                    ProviderSettings.from_environment()

    def test_failed_provider_rolls_back_usage_and_messages(self):
        with patch("app.providers.LocalTemplateProvider.respond", side_effect=RuntimeError("test failure")):
            with self.assertRaises(RuntimeError):
                self.store.reply(self.token, self.profile, self.thread, "Synthetic: sample question")
        self.assertEqual(self.store.usage(self.token, self.profile)["used"], 0)
        self.assertEqual(self.store.messages(self.token, self.profile, self.thread), [])

    def test_v2_upgrade_and_profile_deletion(self):
        self.store.reply(self.token, self.profile, self.thread, "Synthetic: preserved message")
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("DROP TABLE reports")
            con.execute("DROP TABLE report_consent")
            con.execute("DROP TABLE ma_provider_usage")
            con.execute("DROP TABLE appointments")
            con.execute("DROP TABLE appointment_consent")
            con.execute("DROP TABLE reminder_marks")
            con.execute("DROP TABLE reminders")
            con.execute("DROP TABLE reminder_consent")
            con.execute("DROP TABLE circle_audit")
            con.execute("DROP TABLE circle_events")
            con.execute("DROP TABLE circle_shares")
            con.execute("DROP TABLE ma_daily_usage")
            con.execute("DROP TABLE IF EXISTS circle_notification_consent")
            con.execute("DROP TABLE IF EXISTS circle_notification_schedules")
            con.execute("DROP TABLE IF EXISTS notification_consent")
            con.execute("DROP TABLE IF EXISTS notification_receipts")
            con.execute("DROP TABLE IF EXISTS notification_preferences")
            con.execute("DROP TABLE IF EXISTS wellness_checkins")
            con.execute("DROP TABLE IF EXISTS wellness_consent")
            con.execute("PRAGMA user_version=2")
        vault = ProfileVault(self.path)
        token = vault.login("synthetic_test", "synthetic passphrase")
        store = AssistantStore(vault)
        self.assertEqual(len(store.messages(token, self.profile, self.thread)), 2)
        store.reply(token, self.profile, self.thread, "Synthetic: new usage")
        vault.revoke_profile(token, self.profile)
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM ma_daily_usage").fetchone()[0], 0)
