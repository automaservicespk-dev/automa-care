import unittest

from app.model_router import ProviderCandidate, select_provider
from app.safety import clinical_state


class SafetyAndRoutingTests(unittest.TestCase):
    def test_clinical_actions_are_disabled(self):
        state = clinical_state()
        self.assertFalse(state.recommendations_enabled)
        self.assertFalse(state.medication_actions_enabled)
        self.assertFalse(state.real_patient_monitoring_enabled)

    def test_health_data_uses_only_local_model(self):
        candidates = [ProviderCandidate("groq-free", False, True, True, 0.1), ProviderCandidate("ollama", True, True)]
        self.assertEqual(select_provider(candidates, contains_health_data=True, synthetic_data=False, external_enabled=True), "ollama")

    def test_remote_route_switches_at_eighty_percent(self):
        candidates = [ProviderCandidate("groq-free", False, True, True, 0.80)]
        self.assertIsNone(select_provider(candidates, contains_health_data=False, synthetic_data=True, external_enabled=True))

    def test_remote_route_needs_synthetic_data_and_free_quota(self):
        candidate = ProviderCandidate("remote", False, True, True, 0.20)
        self.assertIsNone(select_provider([candidate], contains_health_data=False, synthetic_data=False, external_enabled=True))


if __name__ == "__main__":
    unittest.main()
