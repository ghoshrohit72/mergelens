import os
import unittest
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

import httpx

from app.engine import evaluate, verify_passport
from app.github import GitHubImportError, import_repository, normalize_repository, normalize_workflow

TARGET = "a" * 40
OLD = "b" * 40
REPO = "ghoshrohit72/mergelens"


class GitHubTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.stamp = (self.now - timedelta(minutes=5)).isoformat()
        self.environ = patch.dict(os.environ, {"MERGELENS_GITHUB_TOKEN": "", "MERGELENS_GITHUB_REPOSITORY": ""})
        self.environ.start()
        self.addCleanup(self.environ.stop)
        self.calls = []
        self.runs = [self.run_fixture(20, TARGET, 2), self.run_fixture(19, OLD)]
        self.jobs = {(20, 2): [self.job("Backend Tests", 201, 20, TARGET), self.job("Frontend Build", 202, 20, TARGET)],
                     (19, 1): [self.job("Backend Tests", 191, 19, OLD), self.job("Frontend Build", 192, 19, OLD)]}
        self.head_calls = 0
        self.run_calls = 0
        self.move_head = False
        self.retry_during_import = False
        self.incomplete_jobs = False

    def run_fixture(self, id, sha, attempt=1):
        return {"id": id, "head_sha": sha, "head_branch": "main", "event": "push",
                "head_repository": {"full_name": REPO}, "run_attempt": attempt, "status": "completed",
                "created_at": (self.now-timedelta(minutes=30 if sha == OLD else 10)).isoformat(),
                "updated_at": self.stamp}

    def job(self, name, id, run, sha, conclusion="success", status="completed"):
        return {"id": id, "name": name, "run_id": run, "head_sha": sha, "status": status,
                "conclusion": conclusion, "completed_at": self.stamp if status == "completed" else None,
                "started_at": self.stamp}

    def handler(self, req):
        self.calls.append(req)
        self.assertEqual(req.url.host, "api.github.com")
        self.assertEqual(req.url.scheme, "https")
        self.assertEqual(req.method, "GET")
        path = req.url.path
        if path.endswith("/branches/main"):
            self.head_calls += 1
            sha = OLD if self.move_head and self.head_calls > 1 else TARGET
            return httpx.Response(200, json={"commit":{"sha":sha}})
        if path.endswith("/actions/workflows/ci.yml/runs"):
            self.run_calls += 1
            self.assertEqual(req.url.params["branch"], "main")
            self.assertEqual(req.url.params["event"], "push")
            self.assertEqual(req.url.params["per_page"], "5")
            runs = deepcopy(self.runs)
            if self.retry_during_import and self.run_calls > 1:
                runs[0]["run_attempt"] += 1
            return httpx.Response(200,json={"total_count": len(runs), "workflow_runs":runs})
        if "/attempts/" in path and path.endswith("/jobs"):
            fields = path.split("/")
            key = (int(fields[-4]), int(fields[-2]))
            self.assertEqual(req.url.params["per_page"], "100")
            rows = self.jobs[key]
            return httpx.Response(200,json={"total_count": len(rows)+(1 if self.incomplete_jobs else 0), "jobs": rows})
        return httpx.Response(404)

    def read(self, repo=REPO, handler=None):
        return import_repository(repo,"main","ci.yml",transport=httpx.MockTransport(handler or self.handler))

    def test_normalization(self):
        for value in (REPO, "https://github.com/"+REPO, "https://github.com/"+REPO+".git"):
            self.assertEqual(normalize_repository(value),REPO)
        for value in ("http://github.com/"+REPO, "https://github.com.evil.test/"+REPO,
                      "https://user@github.com/"+REPO, "https://github.com/"+REPO+"?x=y", "a/../b", "a/..", "a/%2e%2e",
                      "https://github.com/"+REPO+"/tree/main"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_repository(value)
        self.assertEqual(normalize_workflow("ci.yaml"),"ci.yaml")
        self.assertEqual(normalize_workflow("123"),"123")
        for value in ("../ci.yml",".github/workflows/ci.yml","https://example.test/ci.yml","0","ci.json"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_workflow(value)

    def test_successful_current_run_and_passport(self):
        bundle = self.read("https://github.com/"+REPO)
        self.assertEqual(bundle.source,"github")
        self.assertEqual(bundle.workflow,"ci.yml")
        self.assertEqual(bundle.target_commit,TARGET)
        self.assertEqual(bundle.evidence[0].run_attempt,2)
        self.assertEqual(bundle.evidence[0].url,f"https://github.com/{REPO}/actions/runs/20/job/201")
        self.assertNotIn("authorization",self.calls[0].headers)
        decision=evaluate(bundle,self.now)
        self.assertEqual(decision["verdict"],"ready")
        self.assertEqual(decision["counts"]["verified"],2)
        self.assertTrue(verify_passport(decision))

    def test_old_commit_never_verifies(self):
        self.runs = self.runs[1:]
        decision = evaluate(self.read(),self.now)
        self.assertEqual(decision["verdict"],"blocked")
        self.assertEqual(decision["counts"]["stale"],2)

    def test_no_runs_blocks_both_required_jobs(self):
        self.runs=[]
        decision=evaluate(self.read(),self.now)
        self.assertEqual(decision["counts"]["missing"],2)
        self.assertEqual(decision["verdict"],"blocked")

    def test_newest_run_missing_job_does_not_fall_back_to_earlier_same_sha(self):
        earlier=self.run_fixture(18,TARGET,1)
        earlier["created_at"]=(self.now-timedelta(hours=1)).isoformat()
        self.runs.append(earlier)
        self.jobs[(18,1)]=[self.job("Frontend Build",181,18,TARGET)]
        self.jobs[(20,2)]=self.jobs[(20,2)][:1]
        decision=evaluate(self.read(),self.now)
        self.assertEqual(decision["verdict"],"blocked")
        self.assertEqual(decision["checks"][1]["status"],"stale")
        self.assertFalse(any("/runs/18/" in str(req.url) for req in self.calls))
        self.assertFalse(any("/runs/20/attempts/1/" in str(req.url) for req in self.calls))

    def test_queued_retry_does_not_evaluate_as_success(self):
        self.jobs[(20,2)][1]=self.job("Frontend Build",202,20,TARGET,"success","queued")
        decision=evaluate(self.read(),self.now)
        self.assertEqual(decision["counts"]["pending"],1)
        self.assertEqual(decision["verdict"],"blocked")

    def test_non_success_conclusions_block(self):
        for conclusion,status in (("failure","failed"),("cancelled","failed"),("timed_out","failed"),("action_required","failed"),("neutral","pending"),("skipped","pending"),("unknown_conclusion","failed")):
            with self.subTest(conclusion=conclusion):
                self.jobs[(20,2)][1]=self.job("Frontend Build",202,20,TARGET,conclusion)
                decision=evaluate(self.read(),self.now)
                self.assertEqual(decision["checks"][1]["status"],status)
                self.assertEqual(decision["verdict"],"blocked")

    def test_reject_mismatched_job_commit(self):
        self.jobs[(20,2)][0]["head_sha"]=OLD
        with self.assertRaises(GitHubImportError):
            self.read()

    def test_reject_duplicate_job_names(self):
        self.jobs[(20,2)].append(self.job("Backend Tests",203,20,TARGET))
        with self.assertRaisesRegex(GitHubImportError,"duplicate"):
            self.read()

    def test_truncated_job_page_refuses_snapshot(self):
        self.incomplete_jobs=True
        with self.assertRaisesRegex(GitHubImportError,"incomplete"):
            self.read()

    def test_head_movement_refuses_snapshot(self):
        self.move_head=True
        with self.assertRaises(GitHubImportError) as caught:
            self.read()
        self.assertEqual(caught.exception.status_code,409)

    def test_new_retry_during_read_refuses_snapshot(self):
        self.retry_during_import=True
        with self.assertRaises(GitHubImportError) as caught:
            self.read()
        self.assertEqual(caught.exception.status_code,409)

    def test_success_without_completed_timestamp_refused(self):
        self.jobs[(20,2)][0]["completed_at"]=None
        with self.assertRaises(GitHubImportError):
            self.read()

    def test_rate_limit_safe_error(self):
        def limited(req):
            return httpx.Response(403,headers={"x-ratelimit-remaining":"0"},json={"message":"private upstream detail"})
        with self.assertRaises(GitHubImportError) as caught:
            self.read(handler=limited)
        self.assertEqual(caught.exception.status_code,429)
        self.assertNotIn("private upstream",str(caught.exception))

    def test_no_redirects_or_private_upstream_body(self):
        calls=[]
        def redirect(req):
            calls.append(req)
            return httpx.Response(302,headers={"location":"https://other.test/"})
        with self.assertRaises(GitHubImportError):
            self.read(handler=redirect)
        self.assertEqual(len(calls),1)

    def test_token_requires_allowlist_and_matching_project(self):
        with patch.dict(os.environ,{"MERGELENS_GITHUB_TOKEN":"fake-token","MERGELENS_GITHUB_REPOSITORY":""}):
            with self.assertRaises(ValueError):
                self.read()
        with patch.dict(os.environ,{"MERGELENS_GITHUB_TOKEN":"fake-token","MERGELENS_GITHUB_REPOSITORY":"other/project"}):
            with self.assertRaises(ValueError):
                self.read()
        self.assertFalse(self.calls)

    def test_token_sent_only_to_github_on_allowed_project(self):
        with patch.dict(os.environ,{"MERGELENS_GITHUB_TOKEN":"fake-token","MERGELENS_GITHUB_REPOSITORY":REPO.upper()}):
            bundle=self.read()
        self.assertTrue(all(req.headers["authorization"]=="Bearer fake-token" for req in self.calls))
        self.assertNotIn("fake-token",bundle.model_dump_json())
