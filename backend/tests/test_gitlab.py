import unittest
from unittest.mock import patch
import httpx
from app.gitlab import import_project, valid_project
from app.demo import CANDIDATE

class GitLabTests(unittest.TestCase):
    def test_project_validation(self):
        self.assertTrue(valid_project("team/project"))
        self.assertFalse(valid_project("https://other.test"))
        self.assertFalse(valid_project("foo/../bar"))
    def test_import(self):
        def handler(req):
            path = req.url.path
            if "/repository/branches/" in path:
                return httpx.Response(200,json={"commit":{"id":CANDIDATE}})
            if path.endswith("/pipelines"):
                return httpx.Response(200,json=[{"id":42,"sha":CANDIDATE}])
            if path.endswith("/jobs"):
                return httpx.Response(200,json=[{"name":"unit-tests","status":"success","finished_at":"2026-12-14T09:00:00Z","created_at":"2026-12-14T08:00:00Z","id":123,"web_url":"https://gitlab.com/team/repo/-/jobs/123"}])
            return httpx.Response(404)
        original = httpx.Client
        def factory(**kwargs):
            return original(**kwargs,transport=httpx.MockTransport(handler))
        with patch("app.gitlab.httpx.Client",side_effect=factory),patch.dict("os.environ",{"GITLAB_TOKEN":"","GITLAB_PROJECT":""}):
            b=import_project("team/repo","main")
        self.assertEqual(b.target_commit,CANDIDATE)
        self.assertEqual(b.evidence[0].pipeline_id,42)
        self.assertEqual(b.evidence[0].commit,CANDIDATE)
    def test_token_project_restriction(self):
        with patch.dict("os.environ",{"GITLAB_TOKEN":"fake","GITLAB_PROJECT":"allowed/repo"}):
            with self.assertRaises(ValueError):
                import_project("other/repo","main")
