import asyncio
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from app.entitlements import Entitlements, FREE_FEATURES, catalog
from app.main import create_app
from app.profile_vault import ProfileVault


class Source:
    def __init__(self, plan):
        self.plan = plan

    def plan_for(self, owner):
        return self.plan


class EntitlementTests(unittest.TestCase):
    def test_known_plans_and_unavailable_benefits(self):
        for plan in ("free", "premium", "family"):
            policy = Entitlements(Source(plan))
            self.assertEqual(policy.resolve("owner"), (plan, FREE_FEATURES))
            self.assertFalse(policy.allows("owner", "extended_exports"))
            self.assertFalse(policy.allows("owner", "unknown"))
        self.assertEqual(Entitlements(Source("invalid")).resolve("owner"), (None, frozenset()))
        self.assertFalse(catalog()["checkout_enabled"])
        self.assertTrue(catalog()["prices_are_illustrative"])

    def test_authenticated_server_enforcement(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive",
                side_effect=lambda p, s: hashlib.sha256(p.encode() + s).digest()):
            vault = ProfileVault(Path(temp) / "care.db")
            vault.register("synthetic_owner", "synthetic passphrase")
            token = vault.login("synthetic_owner", "synthetic passphrase")
            app = create_app(vault=vault)

            async def run():
                transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 5000))
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    self.assertEqual((await client.get("/local/entitlements")).status_code, 401)
                    headers = {"Authorization": "Bearer " + token}
                    result = await client.get("/local/entitlements?plan=family", headers=headers)
                    self.assertEqual(result.json()["plan"], "free")
                    self.assertEqual(result.headers["cache-control"], "no-store")
                    self.assertFalse(result.json()["checkout_enabled"])
                    self.assertEqual((await client.post("/local/entitlements", headers=headers,
                                                        json={"plan": "family"})).status_code, 405)
                    with patch("app.entitlements.FreePlanSource.plan_for", return_value="unknown"):
                        response = await client.get("/local/profiles/nope/reminders", headers=headers)
                        self.assertEqual(response.status_code, 403)
                    with patch("app.entitlements.FreePlanSource.plan_for", side_effect=RuntimeError("private")):
                        response = await client.get("/local/entitlements", headers=headers)
                        self.assertEqual(response.status_code, 503)
                        self.assertNotIn("private", response.text)
                    vault.logout(token)
                    self.assertEqual((await client.get("/local/entitlements", headers=headers)).status_code, 401)
            asyncio.run(run())
