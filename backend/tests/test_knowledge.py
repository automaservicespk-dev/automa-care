from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.assistant_store import AssistantStore
from app.knowledge import KnowledgeIndex, REFERENCES
from app.profile_vault import ProfileVault


class KnowledgeTests(unittest.TestCase):
    def test_source_retrieval_is_topic_scoped_and_literal(self):
        index = KnowledgeIndex()
        results = index.search("Synthetic: appointment questions", "visit_prep")
        self.assertEqual([r["id"] for r in results], ["visit-prep"])
        self.assertTrue(results[0]["url"].startswith("https://www.nhs.uk/"))
        self.assertEqual(index.search("Synthetic: laboratory results", "visit_prep"), [])
        self.assertEqual(index.search('Synthetic: " OR * NEAR( )', "general"), [])
        self.assertEqual(index.search("Synthetic: ", "general"), [])
        self.assertEqual(len({r.id for r in REFERENCES}), len(REFERENCES))

    def test_references_persist_encrypted_and_emergency_skips_retrieval(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_test", "synthetic passphrase")
            token = vault.login("synthetic_test", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_test"}, "synthetic-profile-v1")["id"]
            store = AssistantStore(vault)
            thread = store.create_thread(token, profile, "synthetic_visit", "visit_prep")["id"]
            messages = store.reply(token, profile, thread, "Synthetic: appointment interpreter")
            self.assertEqual(messages[1]["references"][0]["id"], "visit-prep")
            self.assertIn(REFERENCES[0].summary, messages[1]["text"])
            self.assertIn(REFERENCES[0].title, messages[1]["text"])
            self.assertNotIn(b"Preparing questions for a visit", path.read_bytes())
            restarted = ProfileVault(path)
            token = restarted.login("synthetic_test", "synthetic passphrase")
            store = AssistantStore(restarted)
            self.assertEqual(store.messages(token, profile, thread)[1]["references"], messages[1]["references"])
            urgent = store.reply(token, profile, thread, "Synthetic: appointment chest pain")
            self.assertNotIn("references", urgent[1])
            self.assertIn("emergency services now", urgent[1]["text"])

    def test_grounding_rejects_modified_evidence(self):
        index = KnowledgeIndex()
        self.addCleanup(index.close)
        matches = index.answer_matches("appointment interpreter", "visit_prep")
        self.assertEqual(len(matches), 1)
        valid = index.grounded_summary("appointment interpreter", "visit_prep", matches)
        self.assertEqual(valid["id"], "visit-prep")
        for field, value in (("url", "https://example.com/"),
                             ("summary", "Unreviewed advice"),
                             ("revision", "changed"),
                             ("evidence_sha256", "0" * 64)):
            with self.subTest(field=field):
                altered = [{**matches[0], field: value}]
                self.assertIsNone(index.grounded_summary(
                    "appointment interpreter", "visit_prep", altered))
        self.assertIsNone(index.grounded_summary(
            "appointment interpreter", "general", matches))

    def test_weak_matches_are_not_cited(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            vault = ProfileVault(Path(temp) / "care.db")
            vault.register("synthetic_test", "synthetic passphrase")
            token = vault.login("synthetic_test", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_test"}, "synthetic-profile-v1")["id"]
            store = AssistantStore(vault)
            thread = store.create_thread(token, profile, "synthetic_visit", "visit_prep")["id"]
            self.assertTrue(store.knowledge.answer_matches("Synthetic: appointment", "visit_prep"))
            reply = store.reply(token, profile, thread, "Synthetic: appointment")[1]
            self.assertNotIn("references", reply)
            self.assertNotIn("Source:", reply["text"])
            self.assertNotIn("references", store.messages(token, profile, thread)[1])
