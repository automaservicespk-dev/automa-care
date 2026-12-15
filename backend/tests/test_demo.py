import time
import unittest

from fastapi.testclient import TestClient
from app.demo import DemoStore
from app.main import create_app


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(enable_demo=True))

    def session(self):
        response = self.client.post("/demo/sessions", json={"synthetic_only": True})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return {"Authorization": "Bearer " + response.json()["token"]}

    def test_disabled_by_default_and_safety(self):
        client = TestClient(create_app())
        self.assertEqual(client.post("/demo/sessions", json={"synthetic_only": True}).status_code, 404)
        self.assertFalse(client.get("/safety").json()["clinical"]["recommendations_enabled"])
        self.assertFalse(client.get("/plans").json()["checkout_enabled"])

    def test_requires_explicit_consent_and_rejects_free_text(self):
        for body in ({}, {"synthetic_only": False}, {"synthetic_only": "true"},
                     {"synthetic_only": True, "name": "not accepted"}):
            self.assertEqual(self.client.post("/demo/sessions", json=body).status_code, 422)
        auth = self.session()
        for body in ({"kind": "diagnosis"}, {"kind": "check_in", "note": "not accepted"}):
            response = self.client.post("/demo/session/events", headers=auth, json=body)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("not accepted", response.text)

    def test_isolation_and_revocation(self):
        a, b = self.session(), self.session()
        self.assertEqual(self.client.get("/demo/session").status_code, 401)
        added = self.client.post("/demo/session/events", headers=a, json={"kind": "check_in"})
        self.assertEqual(added.status_code, 200)
        self.assertEqual(len(added.json()["events"]), 1)
        self.assertEqual(self.client.get("/demo/session", headers=b).json()["events"], [])
        self.assertEqual(self.client.delete("/demo/session", headers=a).status_code, 204)
        self.assertEqual(self.client.get("/demo/session", headers=a).status_code, 401)
        self.assertEqual(self.client.get("/demo/session", headers=b).status_code, 200)

    def test_expiry_capacity_and_event_limit(self):
        client = TestClient(create_app(enable_demo=True, store=DemoStore(ttl=0.05, capacity=1)))
        token = client.post("/demo/sessions", json={"synthetic_only": True}).json()["token"]
        self.assertEqual(client.post("/demo/sessions", json={"synthetic_only": True}).status_code, 503)
        time.sleep(0.06)
        self.assertEqual(client.get("/demo/session", headers={"Authorization": "Bearer " + token}).status_code, 401)
        self.assertEqual(client.post("/demo/sessions", json={"synthetic_only": True}).status_code, 201)
        auth = self.session()
        for _ in range(50):
            self.assertEqual(self.client.post("/demo/session/events", headers=auth, json={"kind": "check_in"}).status_code, 200)
        self.assertEqual(self.client.post("/demo/session/events", headers=auth, json={"kind": "check_in"}).status_code, 409)
