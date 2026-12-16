import asyncio
from contextlib import closing
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from app.main import create_app
from app.profile_vault import ProfileVault


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "care.db"
        self.derive = patch("app.profile_vault.derive",
                            side_effect=lambda password, salt: hashlib.sha256(password.encode() + salt).digest())
        self.derive.start()
        self.vault = ProfileVault(self.path)
        self.app = create_app(vault=self.vault)
        self.owner = self.account("owner")
        self.other = self.account("other")
        response = self.request("POST", "/local/profiles", self.owner, {
            "label": "synthetic_profile", "age_band": "adult", "synthetic_only": True,
            "consent": True, "consent_version": "synthetic-profile-v1"})
        self.assertEqual(response.status_code, 201)
        self.profile = response.json()["id"]
        self.base = f"/local/profiles/{self.profile}/reminders"
        self.data = {"label": "synthetic_sample", "time_utc": "12:00", "synthetic_only": True,
                     "consent": True, "consent_version": "synthetic-reminder-v1"}

    def tearDown(self):
        self.derive.stop()
        self.temp.cleanup()

    def request(self, method, path, auth=None, body=None):
        async def run():
            transport = httpx.ASGITransport(app=self.app, client=("127.0.0.1", 5000))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                return await client.request(method, path, headers=auth, json=body)
        return asyncio.run(run())

    def account(self, name):
        data = {"handle": "synthetic_" + name, "password": "synthetic passphrase " + name}
        self.assertEqual(self.request("POST", "/local/accounts", body=data).status_code, 201)
        token = self.request("POST", "/local/sessions", body=data).json()["token"]
        return {"Authorization": "Bearer " + token}

    def test_consent_validation_and_isolation(self):
        for change in ({"consent": False}, {"synthetic_only": False}, {"time_utc": "24:00"},
                       {"label": "real name"}, {"extra": "value"}, {"consent_version": "wrong"}):
            self.assertEqual(self.request("POST", self.base, self.owner, {**self.data, **change}).status_code, 422)
        self.assertEqual(self.request("GET", self.base).status_code, 401)
        self.assertEqual(self.request("GET", self.base, self.other).status_code, 404)
        self.assertEqual(self.request("POST", self.base, self.other, self.data).status_code, 404)
        reminder = self.request("POST", self.base, self.owner, self.data).json()["id"]
        self.assertEqual(self.request("DELETE", self.base + "/" + reminder, self.other).status_code, 404)
        self.assertEqual(self.request("PUT", self.base + "/" + reminder + "/today", self.other,
                                      {"status": "done"}).status_code, 404)
        self.assertNotIn(b"synthetic_sample", self.path.read_bytes())
        self.assertNotIn(b"12:00", self.path.read_bytes())

    def test_due_marks_rollover_and_delete(self):
        reminder = self.request("POST", self.base, self.owner, self.data).json()["id"]
        mark = self.base + "/" + reminder + "/today"
        with patch("app.reminder_store.utc_now", return_value=datetime(2026, 12, 15, 11, 59, tzinfo=timezone.utc)):
            self.assertEqual(self.request("GET", self.base, self.owner).json()["summary"]["upcoming"], 1)
            self.assertEqual(self.request("PUT", mark, self.owner, {"status": "done"}).status_code, 409)
        with patch("app.reminder_store.utc_now", return_value=datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)):
            self.assertEqual(self.request("GET", self.base, self.owner).json()["summary"]["due"], 1)
            self.assertEqual(self.request("PUT", mark, self.owner, {"status": "invalid"}).status_code, 422)
            self.assertEqual(self.request("PUT", mark, self.owner, {"status": "done"}).status_code, 204)
            self.assertEqual(self.request("GET", self.base, self.owner).json()["summary"]["done"], 1)
            self.assertEqual(self.request("PUT", mark, self.owner, {"status": "skipped"}).status_code, 204)
            self.assertEqual(self.request("GET", self.base, self.owner).json()["summary"]["skipped"], 1)
        with patch("app.reminder_store.utc_now", return_value=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)):
            self.assertEqual(self.request("GET", self.base, self.owner).json()["summary"]["due"], 1)
        self.assertEqual(self.request("DELETE", self.base + "/" + reminder, self.owner).status_code, 204)
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM reminder_marks").fetchone()[0], 0)
            self.assertEqual({r[0] for r in con.execute("SELECT action FROM reminder_consent")}, {"grant", "revoke"})

    def test_restart_and_profile_deletion(self):
        self.request("POST", self.base, self.owner, self.data)
        vault = ProfileVault(self.path)
        token = vault.login("synthetic_owner", "synthetic passphrase owner")
        self.app = create_app(vault=vault)
        auth = {"Authorization": "Bearer " + token}
        self.assertEqual(self.request("GET", self.base, auth).json()["reminders"][0]["label"], "synthetic_sample")
        self.assertEqual(self.request("DELETE", f"/local/profiles/{self.profile}", auth).status_code, 204)
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM reminders").fetchone()[0], 0)
            self.assertEqual({r[0] for r in con.execute("SELECT action FROM reminder_consent")}, {"grant", "revoke"})

    def test_v4_upgrade_preserves_profiles(self):
        with closing(sqlite3.connect(self.path)) as con, con:
            for table in ("reports", "report_consent", "ma_provider_usage", "appointments", "appointment_consent", "reminder_marks", "reminders", "reminder_consent"):
                con.execute("DROP TABLE " + table)
            con.execute("DROP TABLE IF EXISTS circle_notification_consent")
            con.execute("DROP TABLE IF EXISTS circle_notification_schedules")
            con.execute("DROP TABLE IF EXISTS notification_consent")
            con.execute("DROP TABLE IF EXISTS notification_receipts")
            con.execute("DROP TABLE IF EXISTS notification_preferences")
            con.execute("DROP TABLE IF EXISTS wellness_checkins")
            con.execute("DROP TABLE IF EXISTS wellness_consent")
            con.execute("PRAGMA user_version=4")
        vault = ProfileVault(self.path)
        token = vault.login("synthetic_owner", "synthetic passphrase owner")
        self.assertEqual(vault.list_profiles(token)[0]["label"], "synthetic_profile")
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 11)
