import json
import socket
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import uvicorn
from app.main import create_app


class HttpWorkflowTests(unittest.TestCase):
    def test_synthetic_session_over_http(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen(16)
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_app(enable_demo=True), log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(server.started, "local HTTP server did not start")

            def request(method, path, body=None, token=None):
                headers = {"Content-Type": "application/json"}
                if token:
                    headers["Authorization"] = "Bearer " + token
                data = json.dumps(body).encode() if body is not None else None
                return urlopen(Request(f"http://127.0.0.1:{port}" + path, data=data,
                                       headers=headers, method=method), timeout=5)

            with request("POST", "/demo/sessions", {"synthetic_only": True}) as response:
                token = json.load(response)["token"]
            with request("POST", "/demo/session/events", {"kind": "appointment_note"}, token) as response:
                self.assertEqual(json.load(response)["events"][0]["kind"], "appointment_note")
            with request("GET", "/demo/session", token=token) as response:
                self.assertEqual(len(json.load(response)["events"]), 1)
            with request("DELETE", "/demo/session", token=token) as response:
                self.assertEqual(response.status, 204)
            with self.assertRaises(HTTPError) as error:
                request("GET", "/demo/session", token=token)
            self.assertEqual(error.exception.code, 401)
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()
