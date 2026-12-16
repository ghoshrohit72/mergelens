import unittest
from fastapi.testclient import TestClient
from app.main import create_app
from app.engine import verify_passport

class APITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app("sqlite:///:memory:"))
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None)
    def test_full_flow(self):
        self.assertEqual(self.client.get("/api/health").status_code,200)
        self.assertEqual(self.client.get("/api/history").json(),[])
        bundle = self.client.get("/api/scenarios/drift").json()["bundle"]
        response = self.client.post("/api/evaluate",json=bundle)
        self.assertEqual(response.status_code,200)
        result = response.json()
        self.assertTrue(verify_passport(result["passport"]))
        self.assertEqual(len(self.client.get("/api/history").json()),1)
        self.assertEqual(self.client.get("/api/history/"+result["id"]).json(),result["passport"])
    def test_unknown_resource(self):
        self.assertEqual(self.client.get("/api/scenarios/nope").status_code,404)
        self.assertEqual(self.client.get("/api/history/nope").status_code,404)
    def test_invalid_payload(self):
        self.assertEqual(self.client.post("/api/evaluate",json={}).status_code,422)
    def test_disabled_import(self):
        import os
        from unittest.mock import patch
        with patch.dict(os.environ,{"ENABLE_GITLAB_IMPORT":"false"}):
            self.assertEqual(self.client.post("/api/import/gitlab",json={"project":"test/test"}).status_code,403)
