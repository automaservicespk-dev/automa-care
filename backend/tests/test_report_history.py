import asyncio
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from cryptography.exceptions import InvalidTag
from app.main import create_app
from app.profile_vault import ProfileVault
from app.report_history import extract_fields
from app.report_ocr import TesseractOcr


class ReportHistoryTests(unittest.TestCase):
    def test_extraction(self):
        self.assertEqual(extract_fields("SYNTHETIC AUTOMA CARE\nTest: Example Result: 42\nUnits: example Reference range: 1-9"),
                         {"test": "Example", "result": "42", "units": "example", "reference_range": "1-9"})
        self.assertEqual(extract_fields("unrecognized")["result"], "")

    def test_review_isolation_encryption_replay_revocation(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            vault.register("synthetic_two", "synthetic passphrase")
            one = vault.login("synthetic_one", "synthetic passphrase")
            two = vault.login("synthetic_two", "synthetic passphrase")
            profile = vault.create_profile(one, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            app = create_app(vault=vault, ocr=TesseractOcr(Path(sys.executable)))
            base = f"/local/profiles/{profile}/reports"
            auth = {"Authorization": "Bearer " + one}
            other = {"Authorization": "Bearer " + two}
            headers = {**auth, "Content-Type": "image/png", "X-Synthetic-Only": "true",
                       "X-Consent-Version": "synthetic-ocr-v1"}

            async def run():
                transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 5000))
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    with patch("app.report_ocr.TesseractOcr.scan", return_value={
                            "text": "SYNTHETIC AUTOMA CARE\nTest: Example Result: 42 Units: example",
                            "explanations": [], "notice": "Synthetic only"}):
                        scan = await client.post(base + "/scan", headers=headers, content=b"synthetic")
                    self.assertEqual(scan.status_code, 200)
                    self.assertEqual((await client.get(base, headers=auth)).json()["reports"], [])
                    body = {"ticket": scan.json()["review_ticket"], "fields": scan.json()["fields"],
                            "verified": True, "synthetic_only": True, "consent": True,
                            "consent_version": "synthetic-report-history-v1"}
                    self.assertEqual((await client.post(base, headers=other, json=body)).status_code, 404)
                    for change in ({"verified": False}, {"consent": False}, {"synthetic_only": False},
                                   {"fields": {**body["fields"], "result": "bad\nvalue"}}):
                        self.assertEqual((await client.post(base, headers=auth, json={**body, **change})).status_code, 422)
                    saved = await client.post(base, headers=auth, json=body)
                    self.assertEqual(saved.status_code, 201)
                    report = saved.json()["id"]
                    self.assertEqual((await client.post(base, headers=auth, json=body)).status_code, 404)
                    self.assertEqual((await client.get(base, headers=other)).status_code, 404)
                    self.assertEqual((await client.delete(base + "/" + report, headers=other)).status_code, 404)
                    self.assertEqual((await client.get(base, headers=auth)).json()["reports"][0]["fields"]["result"], "42")
                    summary = (await client.get(base, headers=auth)).json()["reports"][0]["summary"]
                    self.assertEqual(summary["sources"][0]["source_id"], "medlineplus")
                    self.assertIn("qualified clinician", summary["text"])
                    self.assertNotIn(b"Example", path.read_bytes())
                    self.assertEqual((await client.delete(base + "/" + report, headers=auth)).status_code, 204)
                    self.assertEqual((await client.get(base, headers=auth)).json()["reports"], [])
            asyncio.run(run())
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual([r[0] for r in con.execute("SELECT action FROM report_consent ORDER BY recorded_at")],
                                 ["grant", "revoke"])

    def test_profile_deletion_revokes_reports_and_ciphertext_is_authenticated(self):
        from app.report_history import ReportHistory
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            history = ReportHistory(vault)
            history.save(token, profile, {"test": "Example"})
            with closing(sqlite3.connect(path)) as con, con:
                cipher = con.execute("SELECT ciphertext FROM reports").fetchone()[0]
                con.execute("UPDATE reports SET ciphertext=?", (bytes([cipher[0] ^ 1]) + cipher[1:],))
            with self.assertRaises(InvalidTag):
                history.list(token, profile)
            vault.revoke_profile(token, profile)
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM reports").fetchone()[0], 0)
                self.assertEqual({r[0] for r in con.execute("SELECT action FROM report_consent")}, {"grant", "revoke"})
