from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from app.assistant_store import AssistantStore, QuotaExceeded
from app.profile_vault import ProfileVault
from app.provider_router import Candidate, LocalRouter, ProviderCapacity, ProviderUnavailable
from app.providers import LocalTemplateProvider, LocalBriefProvider, ProviderSettings


class LocalRouterTests(unittest.TestCase):
    def test_switch_failure_and_unknown_provider(self):
        router = LocalRouter((Candidate(LocalTemplateProvider(), 5), Candidate(LocalBriefProvider(), 5)))
        self.assertEqual(router.respond("Synthetic: question", {"local-template": 3})[0], "local-template")
        self.assertEqual(router.respond("Synthetic: question", {"local-template": 4})[0], "local-brief")
        with patch("app.providers.LocalTemplateProvider.respond", side_effect=ProviderUnavailable()):
            self.assertEqual(router.respond("Synthetic: question", {})[0], "local-brief")
        with self.assertRaises(ProviderCapacity):
            router.respond("Synthetic: question", {"local-template": 4, "local-brief": 4})
        class External:
            name = "hosted"
        with self.assertRaises(ValueError):
            LocalRouter((Candidate(External(), 5),))

    def test_persistent_switch_and_failure_rollback(self):
        env = {"AUTOMA_CARE_MA_DAILY_LIMIT": "10", "AUTOMA_CARE_MA_TEMPLATE_LIMIT": "5",
               "AUTOMA_CARE_MA_BRIEF_LIMIT": "5", "AUTOMA_CARE_MA_PROVIDER": "local-template"}
        with TemporaryDirectory() as temp, patch.dict(os.environ, env), patch(
                "app.profile_vault.derive", return_value=b"x" * 32):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            store = AssistantStore(vault)
            thread = store.create_thread(token, profile, "synthetic_thread", "general")["id"]
            for _ in range(4):
                store.reply(token, profile, thread, "Synthetic: question")
            restarted = ProfileVault(path)
            token = restarted.login("synthetic_one", "synthetic passphrase")
            store = AssistantStore(restarted)
            store.reply(token, profile, thread, "Synthetic: another question")
            self.assertEqual(store.usage(token, profile)["provider_usage"],
                             {"local-template": 4, "local-brief": 1})
            for _ in range(3):
                store.reply(token, profile, thread, "Synthetic: question")
            with self.assertRaises(QuotaExceeded):
                store.reply(token, profile, thread, "Synthetic: question")
            self.assertEqual(store.usage(token, profile)["used"], 8)

    def test_invalid_provider_limits(self):
        with patch.dict(os.environ, {"AUTOMA_CARE_MA_TEMPLATE_LIMIT": "0"}):
            with self.assertRaises(ValueError):
                ProviderSettings.from_environment()
