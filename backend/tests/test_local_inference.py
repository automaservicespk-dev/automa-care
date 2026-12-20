from contextlib import contextmanager, closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from app.assistant_store import AssistantStore
from app.local_inference import LocalLlamaProvider
from app.profile_vault import ProfileVault
from app.provider_router import ProviderUnavailable
from app.report_history import ReportHistory


@contextmanager
def server(choice="questions", status=200):
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, payload))
            allowed = json.loads(payload["messages"][1]["content"])["allowed"]
            selected = ("review" if "review" in allowed else "questions") if choice == "auto" else choice
            data = json.dumps({"choices": [{"message": {"content": json.dumps({"choice": selected})}}]}).encode()
            self.send_response(status)
            self.end_headers()
            self.wfile.write(data)
        def log_message(self, *args):
            pass
    http = HTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        yield http.server_port, requests
    finally:
        http.shutdown()
        thread.join()
        http.server_close()


class LocalInferenceTests(unittest.TestCase):
    def test_protocol_filters_output_and_never_sends_raw_patient_fields(self):
        context = {"topic": "medication_questions", "medicine_list": True, "reviewed_report": False,
                   "prior_turns": 2, "source_count": 1, "text": "private synthetic secret"}
        with server("medicines") as (port, requests):
            result = LocalLlamaProvider(port).respond_with_context(context)
            self.assertIn("pharmacist", result)
            path, payload = requests[0]
            self.assertEqual(path, "/v1/chat/completions")
            self.assertNotIn("private synthetic secret", json.dumps(payload))
            self.assertEqual(payload["response_format"]["type"], "json_schema")
        with server("diagnose") as (port, _):
            with self.assertRaises(ProviderUnavailable):
                LocalLlamaProvider(port).respond_with_context(context)
        with server(status=503) as (port, _):
            with self.assertRaises(ProviderUnavailable):
                LocalLlamaProvider(port).respond_with_context(context)

    def test_usage_switch_consent_isolation_and_emergency(self):
        with server("auto") as (port, requests), TemporaryDirectory() as temp, patch.dict(os.environ, {
            "AUTOMA_CARE_MA_PROVIDER": "local-llama", "AUTOMA_CARE_LLAMA_PORT": str(port),
            "AUTOMA_CARE_MA_LLAMA_LIMIT": "5", "AUTOMA_CARE_MA_DAILY_LIMIT": "20",
            "AUTOMA_CARE_MA_TEMPLATE_LIMIT": "10", "AUTOMA_CARE_MA_BRIEF_LIMIT": "10",
        }), patch("app.profile_vault.derive", return_value=b"x" * 32):
            vault = ProfileVault(Path(temp) / "care.db")
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            one = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            two = vault.create_profile(token, {"label": "synthetic_two"}, "synthetic-profile-v1")["id"]
            ReportHistory(vault).save(token, one, {"test": "Example", "result": "42"})
            store = AssistantStore(vault)
            thread = store.create_thread(token, one, "synthetic_visit", "visit_prep")["id"]
            other = store.create_thread(token, two, "synthetic_other", "visit_prep")["id"]
            first = store.reply(token, one, thread, "Synthetic: private appointment questions")
            self.assertNotIn("reviewed_report_context", first[1])
            second = store.reply(token, one, thread, "Synthetic: appointment interpreter", True)
            self.assertTrue(second[1]["reviewed_report_context"])
            self.assertIn("reviewed report", second[1]["text"])
            other_reply = store.reply(token, two, other, "Synthetic: appointment questions", True)
            self.assertNotIn("reviewed_report_context", other_reply[1])
            store.reply(token, one, thread, "Synthetic: another question")
            store.reply(token, one, thread, "Synthetic: another question")
            store.reply(token, one, thread, "Synthetic: another question")
            self.assertEqual(store.usage(token, one)["provider_usage"], {"local-llama": 4, "local-template": 1})
            before = len(requests)
            urgent = store.reply(token, one, thread, "Synthetic: cannot breathe", True)
            self.assertIn("emergency services now", urgent[1]["text"])
            self.assertEqual(len(requests), before)
            for _, payload in requests:
                self.assertNotIn("private appointment", json.dumps(payload))
                self.assertNotIn('"42"', json.dumps(payload))

    def test_unavailable_falls_back_without_charging_llama(self):
        with server(status=503) as (port, _), patch.dict(os.environ, {
            "AUTOMA_CARE_MA_PROVIDER": "local-llama", "AUTOMA_CARE_LLAMA_PORT": str(port)
        }):
            from app.providers import ProviderSettings
            name, _ = ProviderSettings.from_environment().router().respond(
                "Synthetic: question", {}, context={"topic": "general"})
            self.assertEqual(name, "local-template")

    def test_connection_refused_and_invalid_configuration(self):
        from app.providers import ProviderSettings
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with self.assertRaises(ProviderUnavailable):
            LocalLlamaProvider(port).respond_with_context({"topic": "general"})
        with patch.dict(os.environ, {"AUTOMA_CARE_MA_PROVIDER": "local-llama",
                                     "AUTOMA_CARE_LLAMA_PORT": "80"}):
            with self.assertRaises(ValueError):
                ProviderSettings.from_environment()

    def test_switches_between_local_models_at_eighty_percent(self):
        from app.providers import ProviderSettings
        with server() as (first, first_requests), server() as (second, second_requests), patch.dict(os.environ, {
            "AUTOMA_CARE_MA_PROVIDER": "local-llama", "AUTOMA_CARE_LLAMA_PORT": str(first),
            "AUTOMA_CARE_LLAMA_BACKUP_PORT": str(second), "AUTOMA_CARE_MA_LLAMA_LIMIT": "5",
            "AUTOMA_CARE_MA_LLAMA_BACKUP_LIMIT": "5"
        }):
            router = ProviderSettings.from_environment().router()
            context = {"topic": "general"}
            self.assertEqual(router.respond("Synthetic: question", {"local-llama": 3}, context=context)[0],
                             "local-llama")
            self.assertEqual(router.respond("Synthetic: question", {"local-llama": 4}, context=context)[0],
                             "local-llama-backup")
            self.assertEqual(router.respond("Synthetic: question", {
                "local-llama": 4, "local-llama-backup": 4}, context=context)[0], "local-template")
            self.assertEqual(len(first_requests), 1)
            self.assertEqual(len(second_requests), 1)

    def test_v8_migration_preserves_existing_usage(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            with closing(sqlite3.connect(path)) as con, con:
                con.execute("DROP TABLE ma_provider_usage")
                con.execute("""CREATE TABLE ma_provider_usage (
                    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
                    day TEXT NOT NULL, provider TEXT NOT NULL CHECK(provider IN ('local-template','local-brief')),
                    calls INTEGER NOT NULL CHECK(calls >= 0), PRIMARY KEY(profile_id, day, provider))""")
                con.execute("INSERT INTO ma_provider_usage VALUES (?, '2026-12-16', 'local-template', 3)", (profile,))
                con.execute("DROP TABLE IF EXISTS circle_notification_consent")
                con.execute("DROP TABLE IF EXISTS circle_notification_schedules")
                con.execute("DROP TABLE IF EXISTS notification_consent")
                con.execute("DROP TABLE IF EXISTS notification_receipts")
                con.execute("DROP TABLE IF EXISTS notification_preferences")
                con.execute("DROP TABLE IF EXISTS wellness_checkins")
                con.execute("DROP TABLE IF EXISTS wellness_consent")
                con.execute("PRAGMA user_version=8")
            ProfileVault(path)
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 12)
                self.assertEqual(con.execute("SELECT calls FROM ma_provider_usage").fetchone()[0], 3)
