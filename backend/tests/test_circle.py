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


class CircleTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "care.db"
        self.derive = patch("app.profile_vault.derive",
                            side_effect=lambda password, salt: hashlib.sha256(password.encode() + salt).digest())
        self.derive.start()
        self.vault = ProfileVault(self.path)
        self.app = create_app(vault=self.vault)
        self.owner = self.account("owner")
        self.carer = self.account("carer")
        self.other = self.account("other")
        profile = self.request("POST", "/local/profiles", self.owner, {
            "label": "synthetic_private", "age_band": "adult", "synthetic_only": True,
            "consent": True, "consent_version": "synthetic-profile-v1"})
        self.assertEqual(profile.status_code, 201)
        self.profile = profile.json()["id"]
        self.base = f"/local/profiles/{self.profile}/circle"

    def tearDown(self):
        self.derive.stop()
        self.temp.cleanup()

    def request(self, method, path, auth=None, body=None, app=None):
        async def run():
            transport = httpx.ASGITransport(app=app or self.app, client=("127.0.0.1", 5000))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                return await client.request(method, path, headers=auth, json=body)
        return asyncio.run(run())

    def account(self, name):
        data = {"handle": "synthetic_" + name, "password": "synthetic passphrase " + name}
        self.assertEqual(self.request("POST", "/local/accounts", body=data).status_code, 201)
        token = self.request("POST", "/local/sessions", body=data).json()["token"]
        return {"Authorization": "Bearer " + token}

    def invite(self):
        response = self.request("POST", self.base, self.owner, {
            "recipient_handle": "synthetic_carer", "consent": True,
            "consent_version": "synthetic-circle-v1"})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_consent_scoping_snapshot_and_revocation(self):
        self.assertEqual(self.request("GET", self.base, self.other).status_code, 404)
        denied = self.request("POST", self.base, self.owner, {
            "recipient_handle": "synthetic_carer", "consent": False,
            "consent_version": "synthetic-circle-v1"})
        self.assertEqual(denied.status_code, 422)
        invite = self.invite()
        share, code = invite["id"], {"code": invite["share_code"]}
        url = "/local/circle/shares/" + share
        self.assertNotIn(invite["share_code"], self.path.read_bytes().decode("latin1"))
        self.assertNotIn(b"synthetic_private", self.path.read_bytes())
        inbox = self.request("GET", "/local/circle/inbox", self.carer).json()["shares"]
        self.assertEqual(inbox[0]["owner_handle"], "synthetic_owner")
        self.assertEqual(self.request("POST", url + "/summary", self.carer, code).status_code, 404)
        self.assertEqual(self.request("POST", url + "/accept", self.carer, {**code, "consent": False, "consent_version": "synthetic-circle-v1"}).status_code, 422)
        self.assertEqual(self.request("POST", url + "/accept", self.other, {**code, "consent": True, "consent_version": "synthetic-circle-v1"}).status_code, 404)
        self.assertEqual(self.request("POST", url + "/accept", self.carer, {"code": "a" * 43, "consent": True, "consent_version": "synthetic-circle-v1"}).status_code, 403)
        self.assertEqual(self.request("POST", url + "/accept", self.carer, {**code, "consent": True, "consent_version": "synthetic-circle-v1"}).status_code, 204)
        self.assertEqual(self.request("POST", url + "/accept", self.carer, {**code, "consent": True, "consent_version": "synthetic-circle-v1"}).status_code, 404)
        self.assertEqual(self.request("POST", url + "/summary", self.other, code).status_code, 404)
        self.assertEqual(self.request("POST", url + "/summary", self.carer, code).json()["label"], "synthetic_private")
        update = {"label": "synthetic_changed", "age_band": "older_adult", "synthetic_only": True}
        self.assertEqual(self.request("PUT", f"/local/profiles/{self.profile}", self.owner, update).status_code, 200)
        self.assertEqual(self.request("POST", url + "/summary", self.carer, code).json()["label"], "synthetic_private")
        self.assertEqual(self.request("DELETE", self.base + "/" + share, self.owner).status_code, 204)
        self.assertEqual(self.request("POST", url + "/summary", self.carer, code).status_code, 404)
        events = self.request("GET", "/local/circle/notifications", self.carer).json()["events"]
        self.assertEqual({event["kind"] for event in events}, {"invited", "revoked"})
        audit = self.request("GET", "/local/circle/audit", self.owner).json()["events"]
        self.assertEqual({event["action"] for event in audit}, {"invited", "accepted", "revoked"})
        self.assertEqual(self.request("GET", "/local/circle/audit", self.other).json()["events"], [])

    def test_expiry_and_profile_deletion(self):
        invite = self.invite()
        url = "/local/circle/shares/" + invite["id"]
        code = {"code": invite["share_code"]}
        with patch("app.circle_store.time", return_value=invite["expires"] + 1):
            self.assertEqual(self.request("POST", url + "/accept", self.carer, {**code, "consent": True, "consent_version": "synthetic-circle-v1"}).status_code, 404)
        self.assertEqual(self.request("POST", url + "/accept", self.carer, {**code, "consent": True, "consent_version": "synthetic-circle-v1"}).status_code, 404)
        with closing(sqlite3.connect(self.path)) as con:
            row = con.execute("SELECT status, ciphertext, key_hash FROM circle_shares WHERE id=?", (invite["id"],)).fetchone()
            self.assertEqual(row, ("expired", None, None))
        invite = self.invite()
        url = "/local/circle/shares/" + invite["id"]
        code = {"code": invite["share_code"]}
        self.assertEqual(self.request("POST", url + "/accept", self.carer, {**code, "consent": True, "consent_version": "synthetic-circle-v1"}).status_code, 204)
        self.assertEqual(self.request("DELETE", f"/local/profiles/{self.profile}", self.owner).status_code, 204)
        self.assertEqual(self.request("POST", url + "/summary", self.carer, code).status_code, 404)
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM circle_shares").fetchone()[0], 0)
        audit = self.request("GET", "/local/circle/audit", self.owner).json()["events"]
        self.assertIn("revoked", {event["action"] for event in audit})
