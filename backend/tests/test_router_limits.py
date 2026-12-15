import unittest

from app.model_router import ProviderCandidate, select_provider


class RouterLimitsTests(unittest.TestCase):
    def test_invalid_or_unknown_quota_never_enables_remote(self):
        for quota in (None, -0.1, float("nan"), float("inf"), 0.8, 1.1):
            with self.subTest(quota=quota):
                candidate = ProviderCandidate("remote", False, True, True, quota)
                self.assertIsNone(select_provider([candidate], contains_health_data=False,
                                                  synthetic_data=True, external_enabled=True))
