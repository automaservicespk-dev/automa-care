from dataclasses import replace
import unittest
from app.knowledge import KnowledgeIndex, REFERENCES


class GroundingTests(unittest.TestCase):
    def test_curated_summary_requires_topic_and_multiple_keywords(self):
        index = KnowledgeIndex()
        query = "Synthetic: appointment interpreter communication"
        matches = index.search(query, "visit_prep")
        evidence = index.grounded_summary(query, "visit_prep", matches)
        self.assertEqual(evidence["id"], "visit-prep")
        self.assertEqual(evidence["summary"], REFERENCES[0].summary)
        self.assertIsNone(index.grounded_summary(query, "general", matches))
        self.assertIsNone(index.grounded_summary("Synthetic: appointment", "visit_prep", matches))
        self.assertIsNone(index.grounded_summary("Synthetic: unrelated", "visit_prep", matches))

    def test_custom_reference_cannot_be_inserted_into_assistant_answer(self):
        custom = replace(REFERENCES[0], id="custom", summary="Unreviewed synthetic claim.")
        index = KnowledgeIndex((custom,))
        query = "Synthetic: appointment interpreter communication"
        matches = index.search(query, "visit_prep")
        self.assertTrue(matches)
        self.assertEqual(index.answer_matches(query, "visit_prep"), [])
        self.assertIsNone(index.grounded_summary(query, "visit_prep", matches))
