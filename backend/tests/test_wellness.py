import asyncio
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from app.main import create_app
from app.profile_vault import ProfileVault
from app.wellness_store import WellnessStore


class WellnessTests(unittest.TestCase):
    def test_checkin_consent_isolation_summary_and_revocation(self):
        now = datetime(2026, 12, 16, 12, tzinfo=timezone.utc)
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32), \
             patch("app.wellness_store.utc_now", return_value=now):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            vault.register("synthetic_two", "synthetic passphrase")
            one = vault.login("synthetic_one", "synthetic passphrase")
            two = vault.login("synthetic_two", "synthetic passphrase")
            profile = vault.create_profile(one, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            app = create_app(vault=vault)
            base = f"/local/profiles/{profile}/wellness"
            data = {"energy": "low", "mood": "steady", "sleep": "usual", "synthetic_only": True,
                    "consent": True, "consent_version": "synthetic-wellness-v1"}
            async def run():
                transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 5000))
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    auth = {"Authorization": "Bearer " + one}
                    other = {"Authorization": "Bearer " + two}
                    self.assertEqual((await client.put(base + "/today", headers=auth,
                        json={**data, "consent": False})).status_code, 422)
                    self.assertEqual((await client.put(base + "/today", headers=other, json=data)).status_code, 404)
                    self.assertEqual((await client.put(base + "/today", headers=auth, json=data)).status_code, 200)
                    summary = (await client.get(base + "/today", headers=auth)).json()
                    self.assertEqual(summary["checkin"]["energy"], "low")
                    self.assertEqual((await client.get(base, headers=other)).status_code, 404)
                    self.assertEqual((await client.get(base + "?before=2026-12-16", headers=auth)).json()["checkins"], [])
                    self.assertEqual((await client.delete(base + "/2026-12-16", headers=auth)).status_code, 204)
                    self.assertIsNone((await client.get(base + "/today", headers=auth)).json()["checkin"])
                    await client.put(base + "/today", headers=auth, json=data)
            asyncio.run(run())
            vault.revoke_profile(one, profile)
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM wellness_checkins").fetchone()[0], 0)
                self.assertEqual([r[0] for r in con.execute("SELECT action FROM wellness_consent ORDER BY recorded_at")],
                                 ["grant", "revoke", "grant", "revoke"])
