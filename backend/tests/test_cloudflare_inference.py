import json
import unittest

from app.cloudflare_inference import CloudflareSelector
from app.provider_router import Candidate, LocalRouter, ProviderUnavailable
from app.providers import LocalTemplateProvider


class CloudflareTests(unittest.TestCase):
    def selector(self, transport):
        return CloudflareSelector("a" * 32, "synthetic-token", "@cf/qwen/qwen3.8-27b",
                                  transport=transport)

    def test_filtered_request_and_validated_response(self):
        def transport(path, headers, body):
            self.assertIn("/ai/v1/chat/completions", path)
            self.assertEqual(headers["Authorization"], "Bearer synthetic-token")
            self.assertNotIn("private text", body)
            return 200, json.dumps({"choices": [{"message": {"content": '{"choice":"questions"}'}}]})

        adapter = self.selector(transport)
        router = LocalRouter([Candidate(adapter, 10)])
        name, response = router.respond("private text", {}, context={"topic": "general", "text": "private text"})
        self.assertEqual(name, adapter.name)
        self.assertIn("question", response)

    def test_failure_and_quota_fall_back(self):
        adapter = self.selector(lambda *args: (429, "{}"))
        router = LocalRouter([Candidate(adapter, 10), Candidate(LocalTemplateProvider(), 10)])
        self.assertEqual(router.respond("Synthetic: question", {}, context={})[0], "local-template")
        self.assertEqual(router.respond("Synthetic: question", {adapter.name: 8}, context={})[0],
                         "local-template")

    def test_unapproved_output_and_model_rejected(self):
        adapter = self.selector(lambda *args: (200, '{"choices":[{"message":{"content":"unsafe"}}]}'))
        with self.assertRaises(ProviderUnavailable):
            adapter.respond_with_context({"topic": "general"})
        with self.assertRaises(ValueError):
            CloudflareSelector("a" * 32, "token", "unreviewed", transport=lambda *args: None)
