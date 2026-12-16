"""Optional actual Dart API client against a disposable local server."""
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
import threading
import time
import unittest
import uvicorn
from app.main import create_app
from app.profile_vault import ProfileVault


@unittest.skipUnless(os.environ.get('AUTOMA_CARE_TEST_DART'), 'Dart executable not configured')
class DartHttpTests(unittest.TestCase):
    def test_real_dart_client(self):
        with TemporaryDirectory() as temp:
            sock = socket.socket()
            sock.bind(('127.0.0.1', 0))
            sock.listen(16)
            port = sock.getsockname()[1]
            server = uvicorn.Server(uvicorn.Config(create_app(vault=ProfileVault(Path(temp)/'care.db')),
                log_level='error', access_log=False, proxy_headers=False))
            thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started and thread.is_alive() and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertTrue(server.started)
                script = Path(__file__).resolve().parents[2]/'mobile/tool/synthetic_http_check.dart'
                run = subprocess.run([os.environ['AUTOMA_CARE_TEST_DART'], str(script), str(port)],
                                     capture_output=True, text=True, timeout=90, check=False)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn('workflow passed', run.stdout)
            finally:
                server.should_exit = True
                thread.join(timeout=10)
                sock.close()
                self.assertFalse(thread.is_alive())
