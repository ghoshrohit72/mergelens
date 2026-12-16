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

    def test_github_disabled_and_meta(self):
        import os
        from unittest.mock import patch
        with patch.dict(os.environ,{"ENABLE_GITHUB_IMPORT":"false","ENABLE_GITLAB_IMPORT":"true"}):
            meta=self.client.get("/api/meta").json()
            self.assertFalse(meta["github_import_enabled"])
            self.assertTrue(meta["gitlab_import_enabled"])
            self.assertEqual(self.client.post("/api/import/github",json={"project":"owner/repo"}).status_code,403)

    def test_github_import_preview_save_and_history(self):
        import os
        from unittest.mock import patch
        from app.demo import scenario
        b=scenario("ready").model_copy(update={"source":"github","project":"owner/repo","workflow":"ci.yml"})
        with patch.dict(os.environ,{"ENABLE_GITHUB_IMPORT":"true"}), patch("app.main.import_repository",return_value=b) as importer:
            result=self.client.post("/api/import/github",json={"project":"owner/repo","branch":"main","workflow":"ci.yml"})
        self.assertEqual(result.status_code,200)
        importer.assert_called_once_with("owner/repo","main","ci.yml")
        body=result.json()
        self.assertEqual(body["bundle"]["source"],"github")
        self.assertEqual(body["bundle"]["workflow"],"ci.yml")
        self.assertTrue(verify_passport(body["passport"]))
        self.assertEqual(self.client.get("/api/history").json(),[])
        saved=self.client.post("/api/evaluate",json=body["bundle"])
        self.assertEqual(saved.status_code,200)
        self.assertEqual(self.client.get("/api/history").json()[0]["source"],"github")

    def test_github_error_is_safe_and_no_evaluation_saved(self):
        import os
        from unittest.mock import patch
        from app.github import GitHubImportError
        with patch.dict(os.environ,{"ENABLE_GITHUB_IMPORT":"true"}), patch("app.main.import_repository",side_effect=GitHubImportError("Rate limited",429)):
            response=self.client.post("/api/import/github",json={"project":"owner/repo"})
        self.assertEqual(response.status_code,429)
        self.assertEqual(response.json()["detail"],"Rate limited")
        self.assertEqual(self.client.get("/api/history").json(),[])
