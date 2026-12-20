from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.assistant_store import AssistantStore
from app.health_context_api import HealthContextCreate
from app.ma_context import HealthContextStore
from app.profile_vault import ProfileVault


class MaRevocationTests(unittest.TestCase):
    def test_revoking_memory_removes_derived_response(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            vault = ProfileVault(Path(temp) / "care.db")
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            store = AssistantStore(vault)
            thread = store.create_thread(token, profile, "synthetic_thread", "visit_prep")["id"]
            memory = HealthContextStore(store).create(token, profile, {"conditions": ["synthetic_condition"]})
            store.reply(token, profile, thread, "Synthetic: appointment questions")
            store.delete_memory(token, profile, memory["id"])
            messages = store.messages(token, profile, thread)
            self.assertEqual(messages[0]["text"], "Synthetic: appointment questions")
            self.assertIn("removed", messages[1]["text"])
            self.assertNotIn("context_ids", messages[1])

    def test_profile_revocation_removes_context_and_records_grants(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            store = AssistantStore(vault)
            store.create_thread(token, profile, "synthetic_thread", "general")
            HealthContextStore(store).create(token, profile, {"conditions": ["synthetic_condition"]})
            vault.revoke_profile(token, profile)
            with closing(sqlite3.connect(path)) as con:
                self.assertEqual(con.execute("SELECT count(*) FROM ma_memories").fetchone()[0], 0)
                events = con.execute("SELECT kind, action, version FROM ma_consent_events WHERE profile_id=?",
                                     (profile,)).fetchall()
                self.assertIn(("memory", "revoke", "synthetic-health-context-v1"), events)
                self.assertIn(("thread", "revoke", "synthetic-thread-v1"), events)
