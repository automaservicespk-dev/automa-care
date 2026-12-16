import asyncio
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from app.circle_store import CircleStore
from app.main import create_app
from app.notification_store import NotificationStore
from app.circle_notifications import CircleNotifications
from app.profile_vault import ProfileVault, Missing
from app.reminder_store import ReminderStore

NOW = datetime(2026, 12, 16, 21, 0, tzinfo=timezone.utc)


class NotificationTests(unittest.TestCase):
    def test_owner_schedule_consent_ack_and_deletion(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32), \
             patch("app.notification_store.utc_now", return_value=NOW):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            vault.register("synthetic_two", "synthetic passphrase")
            one = vault.login("synthetic_one", "synthetic passphrase")
            two = vault.login("synthetic_two", "synthetic passphrase")
            profile = vault.create_profile(one, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            reminders = ReminderStore(vault)
            reminders.create(one, profile, "synthetic_medicine", "12:00")
            store = NotificationStore(vault)
            self.assertEqual(store.events(one, profile), [])
            store.enable(one, profile, "20:00")
            events = store.events(one, profile)
            self.assertEqual({e["kind"] for e in events}, {"reminder", "summary"})
            self.assertNotIn("synthetic_medicine", str(events))
            with self.assertRaises(Missing):
                store.events(two, profile)
            with self.assertRaises(Missing):
                store.acknowledge(two, profile, events[0]["id"])
            store.acknowledge(one, profile, events[0]["id"])
            self.assertEqual(len(store.events(one, profile)), 1)
            store.disable(one, profile)
            self.assertEqual(store.events(one, profile), [])
            store.enable(one, profile, "20:00")
            vault.revoke_profile(one, profile)
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM notification_preferences").fetchone()[0], 0)
                self.assertEqual(con.execute("SELECT count(*) FROM notification_receipts").fetchone()[0], 0)
                self.assertEqual([r[0] for r in con.execute("SELECT action FROM notification_consent ORDER BY recorded_at")],
                                 ["grant", "revoke", "grant", "revoke"])

    def test_circle_requires_both_consents_and_revokes(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32), \
             patch("app.circle_notifications.utc_now", return_value=NOW):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            vault.register("synthetic_two", "synthetic passphrase")
            one = vault.login("synthetic_one", "synthetic passphrase")
            two = vault.login("synthetic_two", "synthetic passphrase")
            profile = vault.create_profile(one, {"label": "synthetic_one", "age_band": "adult"},
                                           "synthetic-profile-v1")["id"]
            circle = CircleStore(vault)
            invite = circle.invite(one, profile, "synthetic_two")
            share = invite["id"]
            circle.accept(two, share, invite["share_code"])
            notices = CircleNotifications(vault)
            with self.assertRaises(Missing):
                notices.owner_enable(two, profile, share, "12:00")
            notices.owner_enable(one, profile, share, "12:00")
            self.assertEqual(notices.feed(two), [])
            with self.assertRaises(Missing):
                notices.recipient_consent(one, share, True)
            notices.recipient_consent(two, share, True)
            event = notices.feed(two)[0]
            self.assertNotIn("synthetic_one", str(event))
            with self.assertRaises(Missing):
                notices.acknowledge(one, event["id"])
            notices.acknowledge(two, event["id"])
            self.assertEqual(notices.feed(two), [])
            notices.owner_enable(one, profile, share, "13:00")
            self.assertEqual(notices.feed(two), [])
            notices.recipient_consent(two, share, True)
            circle.close(one, share, owner_profile=profile)
            self.assertEqual(notices.feed(two), [])
            with self.assertRaises(Missing):
                notices.recipient_consent(two, share, True)
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM circle_notification_schedules").fetchone()[0], 0)
                self.assertEqual(con.execute("SELECT count(*) FROM circle_notification_consent WHERE action='grant'").fetchone()[0], 4)
                self.assertEqual(con.execute("SELECT count(*) FROM circle_notification_consent WHERE action='revoke'").fetchone()[0], 4)
            second = circle.invite(one, profile, "synthetic_two")
            circle.accept(two, second["id"], second["share_code"])
            notices.owner_enable(one, profile, second["id"], "12:00")
            notices.recipient_consent(two, second["id"], True)
            with closing(sqlite3.connect(path)) as con, con:
                con.execute("UPDATE circle_shares SET expires=0 WHERE id=?", (second["id"],))
            self.assertEqual(notices.feed(two), [])
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM circle_notification_schedules").fetchone()[0], 0)
                self.assertEqual(con.execute("SELECT count(*) FROM circle_notification_consent WHERE share_id=? AND action='revoke'",
                                             (second["id"],)).fetchone()[0], 2)

    def test_api_requires_explicit_consent(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            vault = ProfileVault(Path(temp) / "care.db")
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            app = create_app(vault=vault)
            base = f"/local/profiles/{profile}/notifications"
            async def run():
                transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 5000))
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    auth = {"Authorization": "Bearer " + token}
                    data = {"summary_time_utc": "20:00", "consent": True,
                            "consent_version": "synthetic-notifications-v1"}
                    self.assertEqual((await client.get(base)).status_code, 401)
                    self.assertEqual((await client.put(base + "/settings", headers=auth,
                        json={**data, "consent": False})).status_code, 422)
                    self.assertEqual((await client.put(base + "/settings", headers=auth, json=data)).status_code, 204)
                    self.assertEqual((await client.get(base + "/settings", headers=auth)).json()["settings"]["summary_time_utc"], "20:00")
                    self.assertEqual((await client.delete(base + "/settings", headers=auth)).status_code, 204)
            asyncio.run(run())
