"""Native OCR through the authenticated loopback API using synthetic data only."""
import json
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import uvicorn
from app.main import create_app
from app.profile_vault import ProfileVault
from app.report_ocr import TesseractOcr


@unittest.skipUnless(os.environ.get("AUTOMA_CARE_TEST_OCR"), "Native OCR engine not configured")
class NativeReportHttpTests(unittest.TestCase):
    def test_scan_review_persist_revoke(self):
        with TemporaryDirectory() as temp:
            vault = ProfileVault(Path(temp) / "care.db")
            engine = TesseractOcr(Path(os.environ["AUTOMA_CARE_TEST_OCR"]))
            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            sock.listen(16)
            port = sock.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(create_app(vault=vault, ocr=engine),
                log_level="error", proxy_headers=False, access_log=False))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started and thread.is_alive() and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(server.started)

                def request(method, path, body=None, token=None, image=False):
                    headers = {"Content-Type": "image/png" if image else "application/json"}
                    if token:
                        headers["Authorization"] = "Bearer " + token
                    if image:
                        headers.update({"X-Synthetic-Only": "true", "X-Consent-Version": "synthetic-ocr-v1"})
                    data = body if image else json.dumps(body).encode() if body is not None else None
                    with urlopen(Request(f"http://127.0.0.1:{port}" + path, data=data,
                                         headers=headers, method=method), timeout=20) as response:
                        self.assertEqual(response.headers.get("Cache-Control"), "no-store")
                        raw = response.read()
                        return json.loads(raw) if raw else None

                credentials = {"handle": "synthetic_ocr", "password": "synthetic OCR passphrase"}
                request("POST", "/local/accounts", credentials)
                token = request("POST", "/local/sessions", credentials)["token"]
                profile = request("POST", "/local/profiles", {
                    "label": "synthetic_ocr", "age_band": "adult", "synthetic_only": True,
                    "consent": True, "consent_version": "synthetic-profile-v1"}, token)["id"]
                base = f"/local/profiles/{profile}/reports"
                fixture = (Path(__file__).parent / "fixtures/synthetic_report.png").read_bytes()
                scan = request("POST", base + "/scan", fixture, token, image=True)
                self.assertEqual(scan["fields"]["result"], "42")
                self.assertEqual(request("GET", base, token=token)["reports"], [])
                review = {"ticket": scan["review_ticket"], "fields": scan["fields"], "verified": True,
                          "synthetic_only": True, "consent": True, "consent_version": "synthetic-report-history-v1"}
                saved = request("POST", base, review, token)
                self.assertEqual(saved["summary"]["sources"][0]["source_id"], "medlineplus")
                with self.assertRaises(HTTPError) as replay:
                    request("POST", base, review, token)
                self.assertEqual(replay.exception.code, 404)
                self.assertEqual(request("GET", base, token=token)["reports"][0]["fields"], scan["fields"])
                request("DELETE", base + "/" + saved["id"], token=token)
                self.assertEqual(request("GET", base, token=token)["reports"], [])
                request("DELETE", f"/local/profiles/{profile}", token=token)
                request("DELETE", "/local/sessions/current", token=token)
            finally:
                server.should_exit = True
                thread.join(timeout=10)
                sock.close()
                self.assertFalse(thread.is_alive())
