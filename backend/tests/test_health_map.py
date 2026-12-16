import asyncio
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from app.main import create_app
from app.profile_vault import ProfileVault


class HealthMapTests(unittest.TestCase):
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
        result = self.request("POST", "/local/profiles", self.owner, {
            "label": "synthetic_profile", "age_band": "adult", "synthetic_only": True,
            "consent": True, "consent_version": "synthetic-profile-v1"})
        self.assertEqual(result.status_code, 201)
        self.profile = result.json()["id"]
        self.base = f"/local/profiles/{self.profile}"
        self.data = {"label": "synthetic_visit", "day": "2027-01-10", "time_utc": "10:30",
                     "synthetic_only": True, "consent": True, "consent_version": "synthetic-appointment-v1"}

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

    def test_validation_isolation_and_lifecycle(self):
        path = self.base + "/appointments"
        for change in ({"day": "2027-02-30"}, {"time_utc": "25:00"}, {"consent": False},
                       {"synthetic_only": False}, {"label": "real name"}, {"extra": 1}):
            self.assertEqual(self.request("POST", path, self.owner, {**self.data, **change}).status_code, 422)
        self.assertEqual(self.request("GET", self.base + "/health-map").status_code, 401)
        self.assertEqual(self.request("GET", self.base + "/health-map", self.other).status_code, 404)
        self.assertEqual(self.request("POST", path, self.other, self.data).status_code, 404)
        item = self.request("POST", path, self.owner, self.data).json()["id"]
        self.assertNotIn(b"synthetic_visit", self.path.read_bytes())
        self.assertNotIn(b"2027-01-10", self.path.read_bytes())
        self.assertEqual(self.request("POST", f"{path}/{item}/cancel", self.other).status_code, 404)
        self.assertEqual(self.request("POST", f"{path}/{item}/cancel", self.owner).status_code, 204)
        entries = self.request("GET", self.base + "/health-map", self.owner).json()["entries"]
        self.assertEqual((entries[0]["kind"], entries[0]["status"]), ("appointment", "cancelled"))
        self.assertEqual(self.request("DELETE", f"{path}/{item}", self.owner).status_code, 204)
        self.assertEqual(self.request("GET", self.base + "/health-map", self.owner).json()["entries"], [])

    def test_map_combines_reminders_and_profile_deletion(self):
        self.request("POST", self.base + "/appointments", self.owner, self.data)
        self.request("POST", self.base + "/reminders", self.owner, {
            "label": "synthetic_check", "time_utc": "00:00", "synthetic_only": True,
            "consent": True, "consent_version": "synthetic-reminder-v1"})
        entries = self.request("GET", self.base + "/health-map", self.owner).json()["entries"]
        self.assertEqual({entry["kind"] for entry in entries}, {"appointment", "reminder"})
        self.assertEqual([(e["day"], e["time_utc"]) for e in entries],
                         sorted((e["day"], e["time_utc"]) for e in entries))
        self.assertEqual(self.request("DELETE", self.base, self.owner).status_code, 204)
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM appointments").fetchone()[0], 0)
            self.assertEqual({r[0] for r in con.execute("SELECT action FROM appointment_consent")},
                             {"grant", "revoke"})

    def test_v5_migration_preserves_profile(self):
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("DROP TABLE reports")
            con.execute("DROP TABLE report_consent")
            con.execute("DROP TABLE ma_provider_usage")
            con.execute("DROP TABLE appointments")
            con.execute("DROP TABLE appointment_consent")
            con.execute("DROP TABLE IF EXISTS circle_notification_consent")
            con.execute("DROP TABLE IF EXISTS circle_notification_schedules")
            con.execute("DROP TABLE IF EXISTS notification_consent")
            con.execute("DROP TABLE IF EXISTS notification_receipts")
            con.execute("DROP TABLE IF EXISTS notification_preferences")
            con.execute("DROP TABLE IF EXISTS wellness_checkins")
            con.execute("DROP TABLE IF EXISTS wellness_consent")
            con.execute("PRAGMA user_version=5")
        vault = ProfileVault(self.path)
        token = vault.login("synthetic_owner", "synthetic passphrase owner")
        self.assertEqual(vault.list_profiles(token)[0]["id"], self.profile)
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 11)
