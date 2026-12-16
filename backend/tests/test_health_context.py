import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from app.main import create_app
from app.profile_vault import ProfileVault


class HealthContextTests(unittest.TestCase):
    def test_consent_isolation_context_and_revocation(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            path = Path(temp) / "care.db"
            vault = ProfileVault(path)
            app = create_app(vault=vault)
            vault.register("synthetic_one", "synthetic passphrase")
            vault.register("synthetic_two", "synthetic passphrase")
            one = vault.login("synthetic_one", "synthetic passphrase")
            two = vault.login("synthetic_two", "synthetic passphrase")
            p = vault.create_profile(one, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            base = f"/local/profiles/{p}/ma"

            async def run():
                transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 5000))
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    owner = {"Authorization": "Bearer " + one}
                    other = {"Authorization": "Bearer " + two}
                    data = {"conditions": ["synthetic_condition"], "medications": ["synthetic_medicine"],
                            "allergies": [], "support_needs": ["interpreter"],
                            "communication_style": "step_by_step", "synthetic_only": True,
                            "consent": True, "consent_version": "synthetic-health-context-v1"}
                    self.assertEqual((await client.post(base + "/health-context", headers=owner,
                        json={**data, "consent": False})).status_code, 422)
                    self.assertEqual((await client.post(base + "/health-context", headers=owner,
                        json={**data, "conditions": ["real name"]})).status_code, 422)
                    self.assertEqual((await client.post(base + "/health-context", headers=other, json=data)).status_code, 404)
                    saved = await client.post(base + "/health-context", headers=owner, json=data)
                    self.assertEqual(saved.status_code, 201, saved.text)
                    item = saved.json()["id"]
                    self.assertEqual((await client.post(base + "/health-context", headers=owner, json=data)).status_code, 409)
                    self.assertEqual((await client.get(base + "/health-context", headers=other)).status_code, 404)
                    self.assertNotIn(b"synthetic_condition", path.read_bytes())
                    thread = (await client.post(base + "/threads", headers=owner, json={
                        "title": "synthetic_visit", "topic": "visit_prep", "synthetic_only": True,
                        "consent": True, "consent_version": "synthetic-thread-v1"})).json()["id"]
                    url = base + f"/threads/{thread}/messages"
                    message = {"text": "Synthetic: prepare appointment questions", "synthetic_only": True}
                    answer = (await client.post(url, headers=owner, json=message)).json()["messages"][1]
                    self.assertIn("interpreter", answer["text"])
                    self.assertNotIn("synthetic_condition", answer["text"])
                    self.assertIn("condition notes", answer["text"])
                    medicine_thread = (await client.post(base + "/threads", headers=owner, json={
                        "title": "synthetic_medicines", "topic": "medication_questions", "synthetic_only": True,
                        "consent": True, "consent_version": "synthetic-thread-v1"})).json()["id"]
                    medicine_answer = (await client.post(base + f"/threads/{medicine_thread}/messages",
                        headers=owner, json={"text": "Synthetic: prepare pharmacist questions",
                                             "synthetic_only": True})).json()["messages"][1]["text"]
                    self.assertIn("medicine list", medicine_answer)
                    self.assertNotIn("synthetic_medicine", medicine_answer)
                    self.assertNotIn("condition notes", medicine_answer)
                    urgent = (await client.post(url, headers=owner, json={
                        "text": "Synthetic: cannot breathe", "synthetic_only": True})).json()["messages"][1]
                    self.assertNotIn("context_ids", urgent)
                    self.assertNotIn("references", urgent)
                    self.assertEqual((await client.delete(base + "/memories/" + item, headers=other)).status_code, 404)
                    self.assertEqual((await client.delete(base + "/memories/" + item, headers=owner)).status_code, 204)
                    answer = (await client.post(url, headers=owner, json=message)).json()["messages"][1]
                    self.assertNotIn("interpreter", answer["text"])
                    events = (await client.get(base + "/consent", headers=owner)).json()["events"]
                    self.assertTrue(any(e["version"] == "synthetic-health-context-v1" and
                                        e["action"] == "revoke" for e in events))
            asyncio.run(run())
