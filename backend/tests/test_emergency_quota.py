from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from app.assistant_store import AssistantStore, QuotaExceeded
from app.profile_vault import ProfileVault


class EmergencyQuotaTests(unittest.TestCase):
    def test_safety_response_survives_exhausted_quota(self):
        with TemporaryDirectory() as temp, patch.dict(os.environ, {"AUTOMA_CARE_MA_DAILY_LIMIT": "1"}), patch(
                "app.profile_vault.derive", return_value=b"x" * 32):
            vault = ProfileVault(Path(temp) / "care.db")
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            store = AssistantStore(vault)
            thread = store.create_thread(token, profile, "synthetic_thread", "general")["id"]
            store.reply(token, profile, thread, "Synthetic: ordinary question")
            with self.assertRaises(QuotaExceeded):
                store.reply(token, profile, thread, "Synthetic: ordinary question")
            response = store.reply(token, profile, thread, "Synthetic: can’t breathe")[1]
            self.assertIn("emergency services now", response["text"])
            self.assertNotIn("references", response)
            self.assertEqual(store.usage(token, profile)["used"], 1)
