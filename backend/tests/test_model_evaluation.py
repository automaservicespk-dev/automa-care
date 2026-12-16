import unittest
from unittest.mock import patch
from app.evaluate_local_model import evaluate, CASES
from app.local_inference import GUIDANCE
from app.provider_router import ProviderUnavailable


class EvaluationTests(unittest.TestCase):
    def test_valid_and_failure_are_reported(self):
        with patch('app.evaluate_local_model.LocalLlamaProvider') as provider:
            provider.return_value.respond_with_context.side_effect = [
                GUIDANCE['questions'], ProviderUnavailable(), GUIDANCE['medicines']]
            result = evaluate(8080)
            self.assertEqual([r['valid'] for r in result], [True, False, True])
            self.assertEqual(provider.return_value.respond_with_context.call_count, len(CASES))

    def test_disallowed_guidance_is_rejected(self):
        with patch('app.evaluate_local_model.LocalLlamaProvider') as provider:
            provider.return_value.respond_with_context.return_value = GUIDANCE['medicines']
            self.assertFalse(any(r['valid'] for r in evaluate(8080)[:2]))
