from dataclasses import asdict, replace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.knowledge import KnowledgeIndex, REFERENCES
from app.knowledge_ingest import configured_index, load_references, MAX_FILE_BYTES


class KnowledgeIngestionTests(unittest.TestCase):
    def test_registry_validation_and_traceability(self):
        ref = replace(REFERENCES[0], id="visit-extra", revision="2")
        with TemporaryDirectory() as temp:
            path = Path(temp) / "references.json"
            path.write_text(json.dumps([asdict(ref)]), encoding="utf-8")
            loaded = load_references(path)
            self.assertEqual(loaded, (ref,))
            with patch.dict(os.environ, {"AUTOMA_CARE_KNOWLEDGE_FILE": str(path)}):
                result = configured_index().search("Synthetic: interpreter communication", "visit_prep")
            entry = next(r for r in result if r["id"] == "visit-extra")
            self.assertEqual(entry["source_id"], "nhs")
            self.assertEqual(len(entry["evidence_sha256"]), 64)
            self.assertEqual(entry["revision"], "2")
            self.assertTrue(entry["terms_url"].startswith("https://"))

    def test_reject_untrusted_inputs_and_duplicates(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "references.json"
            row = asdict(REFERENCES[0])
            for change in ({"url": "https://www.nhs.uk.attacker.invalid/"}, {"url": "http://www.nhs.uk/"},
                           {"url": "https://www.nhs.uk@attacker.invalid/"}, {"source_id": "unknown"},
                           {"original_summary": False}, {"topic": "diagnosis"}, {"summary": ""}):
                path.write_text(json.dumps([{**row, **change}]), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_references(path)
            path.write_text(json.dumps([row, row]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_references(path)
            path.write_bytes(b"x" * (MAX_FILE_BYTES + 1))
            with self.assertRaises(ValueError):
                load_references(path)
            with self.assertRaises(ValueError):
                KnowledgeIndex((REFERENCES[0], REFERENCES[0]))

    def test_retrieval_scenarios_and_no_match(self):
        index = KnowledgeIndex()
        for query, topic, expected in (
            ("Synthetic: pharmacist medicine list", "medication_questions", "medicine-list"),
            ("Synthetic: laboratory reference range", "general", "lab-results"),
            ("Synthetic: interpreter appointment", "visit_prep", "visit-prep"),
            ("Synthetic: sleep notes", "wellness", "wellness-notes"),
        ):
            with self.subTest(query=query):
                self.assertEqual(index.search(query, topic)[0]["id"], expected)
        self.assertEqual(index.search("Synthetic: xyzzy unrelated", "general"), [])
        self.assertEqual(index.search("Synthetic: sleep", "unknown"), [])
