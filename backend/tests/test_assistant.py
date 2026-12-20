import asyncio
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from cryptography.exceptions import InvalidTag
from app.main import create_app
from app.profile_vault import ProfileVault


class AssistantTests(unittest.TestCase):
    def test_mock_cloudflare_full_message_lifecycle(self):
        import json
        from app.cloudflare_inference import CloudflareSelector
        from app.provider_router import Candidate, LocalRouter
        from app.providers import LocalTemplateProvider

        requests = []

        def transport(path, headers, body):
            requests.append(body)
            return 200, json.dumps({"choices": [{"message": {"content": '{"choice":"questions"}'}}]})

        adapter = CloudflareSelector("a" * 32, "synthetic-token", "@cf/qwen/qwen3.8-27b",
                                     transport=transport)
        router = LocalRouter([Candidate(adapter, 2), Candidate(LocalTemplateProvider(), 10)])
        auth = self.account("one")
        base = self.profile(auth, "one")
        thread = self.thread(auth, base, "visit_prep")
        memory = self.request("POST", base + "/ma/memories", auth, {
            "topic": "visit_prep", "text": "Synthetic: private preference", "synthetic_only": True,
            "consent": True, "consent_version": "synthetic-memory-v1"})
        self.assertEqual(memory.status_code, 201)
        with patch("app.providers.ProviderSettings.router", return_value=router):
            result = self.request("POST", thread + "/messages", auth, {
                "text": "Synthetic: appointment interpreter", "synthetic_only": True})
            self.assertEqual(result.status_code, 201)
            self.assertIn("references", result.json()["messages"][1])
            self.assertNotIn("private preference", requests[0])
            urgent = self.request("POST", thread + "/messages", auth, {
                "text": "Synthetic: cannot breathe", "synthetic_only": True})
            self.assertIn("emergency services now", urgent.json()["messages"][1]["text"])
            self.assertEqual(len(requests), 1)
            self.assertEqual(self.request("DELETE", base + "/ma/memories/" + memory.json()["id"], auth).status_code, 204)
            history = self.request("GET", thread + "/messages", auth).json()["messages"]
            self.assertIn("removed", history[1]["text"])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "care.db"
        self.vault = ProfileVault(self.path)
        self.app = create_app(vault=self.vault)
        self.derive = patch("app.profile_vault.derive", side_effect=lambda p, s: hashlib.sha256(p.encode() + s).digest())
        self.derive.start()

    def tearDown(self):
        self.derive.stop()
        self.temp.cleanup()

    def request(self, method, path, auth=None, data=None, app=None, peer="127.0.0.1"):
        async def run():
            transport = httpx.ASGITransport(app=app or self.app, client=(peer, 5000))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                return await client.request(method, path, headers=auth, json=data)
        return asyncio.run(run())

    def account(self, name):
        credentials = {"handle": "synthetic_" + name, "password": "synthetic passphrase " + name}
        self.assertEqual(self.request("POST", "/local/accounts", data=credentials).status_code, 201)
        login = self.request("POST", "/local/sessions", data=credentials)
        return {"Authorization": "Bearer " + login.json()["token"]}

    def profile(self, auth, label):
        data = {"label": "synthetic_" + label, "age_band": "adult", "synthetic_only": True,
                "consent": True, "consent_version": "synthetic-profile-v1"}
        response = self.request("POST", "/local/profiles", auth, data)
        self.assertEqual(response.status_code, 201)
        return "/local/profiles/" + response.json()["id"]

    def thread(self, auth, base, topic="wellness"):
        data = {"title": "synthetic_thread", "topic": topic, "synthetic_only": True,
                "consent": True, "consent_version": "synthetic-thread-v1"}
        response = self.request("POST", base + "/ma/threads", auth, data)
        self.assertEqual(response.status_code, 201, response.text)
        return base + "/ma/threads/" + response.json()["id"]

    def test_conversations_memory_consent_and_deletion(self):
        auth = self.account("one")
        base = self.profile(auth, "one")
        thread = self.thread(auth, base)
        text = {"text": "Synthetic: prepare a question about sleep", "synthetic_only": True}
        response = self.request("POST", thread + "/messages", auth, text)
        self.assertEqual(response.status_code, 201)
        self.assertEqual([m["role"] for m in response.json()["messages"]], ["user", "assistant"])
        self.assertIn("cannot diagnose", response.json()["messages"][1]["text"])
        self.assertEqual(len(self.request("GET", thread + "/messages", auth).json()["messages"]), 2)
        self.assertEqual(self.request("GET", thread + "/context", auth).json()["memories"], [])
        memory = {"topic": "wellness", "text": "Synthetic: prefers short summaries", "synthetic_only": True,
                  "consent": True, "consent_version": "synthetic-memory-v1"}
        result = self.request("POST", base + "/ma/memories", auth, memory)
        self.assertEqual(result.status_code, 201)
        item = result.json()["id"]
        self.assertEqual(len(self.request("GET", thread + "/context", auth).json()["memories"]), 1)
        other = self.thread(auth, base, "visit_prep")
        self.assertEqual(self.request("GET", other + "/context", auth).json()["memories"], [])
        self.assertNotIn(text["text"].encode(), self.path.read_bytes())
        self.assertNotIn(memory["text"].encode(), self.path.read_bytes())
        self.assertEqual(self.request("DELETE", base + "/ma/memories/" + item, auth).status_code, 204)
        self.assertEqual(self.request("GET", thread + "/context", auth).json()["memories"], [])
        self.assertEqual(self.request("DELETE", thread, auth).status_code, 204)
        self.assertEqual(self.request("GET", thread + "/messages", auth).status_code, 404)
        events = self.request("GET", base + "/ma/consent", auth).json()["events"]
        self.assertEqual([(e["kind"], e["action"]) for e in events],
                         [("thread", "grant"), ("memory", "grant"), ("thread", "grant"),
                          ("memory", "revoke"), ("thread", "revoke")])

    def test_isolation_validation_and_escalation(self):
        a, b = self.account("one"), self.account("two")
        base, other = self.profile(a, "one"), self.profile(a, "two")
        thread = self.thread(a, base)
        self.assertEqual(self.request("GET", base + "/ma/threads", b).status_code, 404)
        self.assertEqual(self.request("GET", thread + "/messages", b).status_code, 404)
        self.assertEqual(self.request("GET", other + "/ma/threads/" + thread.split("/")[-1] + "/messages", a).status_code, 404)
        self.assertEqual(self.request("GET", base + "/ma/threads").status_code, 401)
        self.assertEqual(self.request("GET", base + "/ma/threads", a, peer="192.0.2.1").status_code, 403)
        for data in ({"text": "not synthetic", "synthetic_only": True},
                     {"text": "Synthetic: test", "synthetic_only": False},
                     {"text": "Synthetic: test", "synthetic_only": True, "extra": 1}):
            self.assertEqual(self.request("POST", thread + "/messages", a, data).status_code, 422)
        memory = {"topic": "wellness", "text": "Synthetic: test", "synthetic_only": True,
                  "consent": False, "consent_version": "synthetic-memory-v1"}
        self.assertEqual(self.request("POST", base + "/ma/memories", a, memory).status_code, 422)
        result = self.request("POST", thread + "/messages", a,
                              {"text": "Synthetic: cannot breathe", "synthetic_only": True})
        self.assertIn("emergency services now", result.json()["messages"][1]["text"])

    def test_emergency_at_thread_limit_is_not_persisted(self):
        auth = self.account("one")
        base = self.profile(auth, "one")
        thread = self.thread(auth, base)
        with patch("app.assistant_store.MAX_THREAD_MESSAGES", 0):
            emergency = self.request("POST", thread + "/messages", auth,
                                     {"text": "Synthetic: cannot breathe", "synthetic_only": True})
            self.assertEqual(emergency.status_code, 201)
            message = emergency.json()["messages"][0]
            self.assertFalse(message["persisted"])
            self.assertIn("emergency services now", message["text"])
            ordinary = self.request("POST", thread + "/messages", auth,
                                    {"text": "Synthetic: prepare questions", "synthetic_only": True})
            self.assertEqual(ordinary.status_code, 409)
        self.assertEqual(self.request("GET", thread + "/messages", auth).json()["messages"], [])

    def test_restart_tamper_and_profile_cascade(self):
        auth = self.account("one")
        base = self.profile(auth, "one")
        thread = self.thread(auth, base)
        self.request("POST", thread + "/messages", auth,
                     {"text": "Synthetic: private sample", "synthetic_only": True})
        restarted = create_app(vault=ProfileVault(self.path))
        self.assertEqual(self.request("GET", thread + "/messages", auth, app=restarted).status_code, 401)
        with closing(sqlite3.connect(self.path)) as con, con:
            con.execute("UPDATE ma_messages SET role='assistant' WHERE role='user'")
        with self.assertRaises(InvalidTag):
            self.request("GET", thread + "/messages", auth)
        self.assertEqual(self.request("DELETE", base, auth).status_code, 204)
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM ma_messages").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT count(*) FROM ma_threads").fetchone()[0], 0)

    def test_upgrade_preserves_v1_profiles(self):
        auth = self.account("one")
        base = self.profile(auth, "one")
        with closing(sqlite3.connect(self.path)) as con, con:
            for table in ("reports", "report_consent", "ma_provider_usage", "appointments", "appointment_consent", "reminder_marks", "reminders", "reminder_consent", "circle_audit", "circle_events", "circle_shares", "ma_daily_usage", "ma_messages", "ma_threads", "ma_memories", "ma_consent_events"):
                con.execute("DROP TABLE " + table)
            con.execute("DROP TABLE IF EXISTS circle_notification_consent")
            con.execute("DROP TABLE IF EXISTS circle_notification_schedules")
            con.execute("DROP TABLE IF EXISTS notification_consent")
            con.execute("DROP TABLE IF EXISTS notification_receipts")
            con.execute("DROP TABLE IF EXISTS notification_preferences")
            con.execute("DROP TABLE IF EXISTS wellness_checkins")
            con.execute("DROP TABLE IF EXISTS wellness_consent")
            con.execute("PRAGMA user_version=1")
        upgraded = ProfileVault(self.path)
        token = upgraded.login("synthetic_one", "synthetic passphrase one")
        self.assertEqual(upgraded.list_profiles(token)[0]["label"], "synthetic_one")
        with closing(sqlite3.connect(self.path)) as con:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 11)
