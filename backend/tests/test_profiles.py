import asyncio
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from cryptography.exceptions import InvalidTag
from app.main import create_app
from app.profile_vault import Busy, InvalidLogin, ProfileVault


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "care.db"
        self.vault = ProfileVault(self.path)
        self.app = create_app(vault=self.vault)
        self.credentials = {"handle": "synthetic_alex", "password": "synthetic passphrase one"}
        self.profile = {"label": "synthetic_alex", "age_band": "adult", "synthetic_only": True,
                        "consent": True, "consent_version": "synthetic-profile-v1"}

    def tearDown(self):
        self.temp.cleanup()

    def request(self, method, path, *, app=None, peer="127.0.0.1", base="http://127.0.0.1", **kwargs):
        async def run():
            transport = httpx.ASGITransport(app=app or self.app, client=(peer, 5000))
            async with httpx.AsyncClient(transport=transport, base_url=base) as client:
                return await client.request(method, path, **kwargs)
        return asyncio.run(run())

    def account(self, credentials=None):
        credentials = credentials or self.credentials
        self.assertEqual(self.request("POST", "/local/accounts", json=credentials).status_code, 201)
        response = self.request("POST", "/local/sessions", json=credentials)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return {"Authorization": "Bearer " + response.json()["token"]}

    def test_persistence_encryption_consent_and_revocation(self):
        auth = self.account()
        response = self.request("POST", "/local/profiles", headers=auth, json=self.profile)
        self.assertEqual(response.status_code, 201)
        profile_id = response.json()["id"]
        self.assertNotIn(b'"age_band"', self.path.read_bytes())
        self.assertNotIn(self.credentials["password"].encode(), self.path.read_bytes())
        self.assertEqual(self.request("GET", "/local/consent", headers=auth).json()["events"][0]["action"], "grant")
        updated = {"label": "synthetic_updated", "age_band": "older_adult", "synthetic_only": True}
        self.assertEqual(self.request("PUT", "/local/profiles/" + profile_id, headers=auth, json=updated).status_code, 200)
        # A new process must authenticate again, but retains the encrypted profile.
        restarted = create_app(vault=ProfileVault(self.path))
        self.assertEqual(self.request("GET", "/local/profiles", app=restarted, headers=auth).status_code, 401)
        login = self.request("POST", "/local/sessions", app=restarted, json=self.credentials)
        new_auth = {"Authorization": "Bearer " + login.json()["token"]}
        self.assertEqual(self.request("GET", "/local/profiles", app=restarted, headers=new_auth).json()["profiles"][0]["label"], "synthetic_updated")
        self.assertEqual(self.request("DELETE", "/local/profiles/" + profile_id, app=restarted, headers=new_auth).status_code, 204)
        self.assertEqual(self.request("GET", "/local/profiles", app=restarted, headers=new_auth).json()["profiles"], [])
        events = self.request("GET", "/local/consent", app=restarted, headers=new_auth).json()["events"]
        self.assertEqual([e["action"] for e in events], ["grant", "revoke"])
        self.assertEqual(self.request("DELETE", "/local/sessions/current", app=restarted, headers=new_auth).status_code, 204)
        self.assertEqual(self.request("GET", "/local/profiles", app=restarted, headers=new_auth).status_code, 401)

    def test_isolation_and_validation(self):
        a = self.account()
        b = self.account({"handle": "synthetic_blair", "password": "synthetic passphrase two"})
        profile_id = self.request("POST", "/local/profiles", headers=a, json=self.profile).json()["id"]
        self.assertEqual(self.request("GET", "/local/profiles", headers=b).json()["profiles"], [])
        self.assertEqual(self.request("GET", "/local/consent", headers=b).json()["events"], [])
        self.assertEqual(self.request("DELETE", "/local/profiles/" + profile_id, headers=b).status_code, 404)
        update = {"label": "synthetic_other", "age_band": "adult", "synthetic_only": True}
        self.assertEqual(self.request("PUT", "/local/profiles/" + profile_id, headers=b, json=update).status_code, 404)
        for change in ({"consent": False}, {"synthetic_only": False}, {"label": "Real Name"}, {"extra": "private"}):
            response = self.request("POST", "/local/profiles", headers=a, json={**self.profile, **change})
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("private", response.text)
        self.assertEqual(self.request("GET", "/local/profiles").status_code, 401)
        self.assertEqual(self.request("GET", "/local/profiles", headers=a, peer="192.0.2.1").status_code, 403)
        self.assertEqual(self.request("GET", "/local/profiles", headers=a, base="http://evil.test").status_code, 403)
        self.assertEqual(self.request("GET", "/local/profiles", headers={**a, "Origin": "https://evil.test"}).status_code, 403)
        self.assertEqual(self.request("POST", "/local/sessions", json={**self.credentials, "password": "wrong passphrase"}).status_code, 401)
        self.assertEqual(self.request("GET", "/local/profiles", app=create_app(), headers=a).status_code, 404)

    def test_tampering_is_detected(self):
        self.vault.register(self.credentials["handle"], self.credentials["password"])
        token = self.vault.login(self.credentials["handle"], self.credentials["password"])
        self.vault.create_profile(token, {"label": "synthetic_a", "age_band": "adult", "synthetic_only": True}, "synthetic-profile-v1")
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("UPDATE profiles SET ciphertext=?", (b"corrupted",))
        with self.assertRaises(InvalidTag):
            self.vault.list_profiles(token)

    def test_expiry_and_rate_limit(self):
        with patch("app.profile_vault.derive", return_value=b"x" * 32):
            self.vault.register("synthetic_test", "synthetic passphrase")
            token = self.vault.login("synthetic_test", "synthetic passphrase")
            with patch("app.profile_vault.monotonic", return_value=10**12):
                with self.assertRaises(InvalidLogin):
                    self.vault.list_profiles(token)
            for _ in range(18):
                with self.assertRaises(InvalidLogin):
                    self.vault.login("unknown", "synthetic passphrase")
            with self.assertRaises(Busy):
                self.vault.login("unknown", "synthetic passphrase")

    def test_unrecognized_database_is_preserved(self):
        other = Path(self.temp.name) / "other.db"
        with closing(sqlite3.connect(other)) as con, con:
            con.execute("CREATE TABLE unrelated (value TEXT)")
        with self.assertRaises(ValueError):
            ProfileVault(other)
        with closing(sqlite3.connect(other)) as con:
            self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE name='unrelated'").fetchone())
