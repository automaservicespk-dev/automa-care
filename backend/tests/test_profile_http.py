"""Real loopback HTTP regression with synthetic data and a temporary database."""
import json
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


class ProfileHttpTests(unittest.TestCase):
    def test_authenticated_workspace_lifecycle(self):
        with TemporaryDirectory() as temp:
            vault = ProfileVault(Path(temp) / "care.db")
            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            sock.listen(16)
            port = sock.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(create_app(vault=vault), log_level="error",
                                                   proxy_headers=False, access_log=False))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started and thread.is_alive() and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(server.started, "local HTTP server did not start")

                def request(method, path, data=None, token=None):
                    headers = {"Content-Type": "application/json"}
                    if token:
                        headers["Authorization"] = "Bearer " + token
                    body = json.dumps(data).encode() if data is not None else None
                    with urlopen(Request(f"http://127.0.0.1:{port}" + path, data=body,
                                         headers=headers, method=method), timeout=10) as response:
                        raw = response.read()
                        return json.loads(raw) if raw else None

                credentials = {"handle": "synthetic_http", "password": "synthetic HTTP passphrase"}
                request("POST", "/local/accounts", credentials)
                token = request("POST", "/local/sessions", credentials)["token"]
                profile = request("POST", "/local/profiles", {
                    "label": "synthetic_http", "age_band": "adult", "synthetic_only": True,
                    "consent": True, "consent_version": "synthetic-profile-v1"}, token)["id"]
                base = f"/local/profiles/{profile}"
                self.assertEqual(request("GET", "/local/entitlements", token=token)["plan"], "free")
                thread_id = request("POST", base + "/ma/threads", {
                    "title": "synthetic_thread", "topic": "wellness", "synthetic_only": True,
                    "consent": True, "consent_version": "synthetic-thread-v1"}, token)["id"]
                reply = request("POST", base + f"/ma/threads/{thread_id}/messages",
                                {"text": "Synthetic: prepare a visit question", "synthetic_only": True}, token)
                self.assertEqual(len(reply["messages"]), 2)
                reminder = request("POST", base + "/reminders", {
                    "label": "synthetic_check", "time_utc": "00:00", "synthetic_only": True,
                    "consent": True, "consent_version": "synthetic-reminder-v1"}, token)["id"]
                request("PUT", base + f"/reminders/{reminder}/today", {"status": "done"}, token)
                self.assertEqual(request("GET", base + "/health-map", token=token)["entries"][0]["status"], "done")
                request("DELETE", base, token=token)
                with self.assertRaises(HTTPError) as missing:
                    request("GET", base + "/health-map", token=token)
                self.assertEqual(missing.exception.code, 404)
                request("DELETE", "/local/sessions/current", token=token)
                with self.assertRaises(HTTPError) as expired:
                    request("GET", "/local/entitlements", token=token)
                self.assertEqual(expired.exception.code, 401)
            finally:
                server.should_exit = True
                thread.join(timeout=10)
                sock.close()
                self.assertFalse(thread.is_alive(), "local HTTP server did not stop")
