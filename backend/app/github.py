"""Bounded, read-only GitHub Actions evidence import for a selected push workflow."""
import os
import re
from datetime import datetime
from urllib.parse import quote, urlsplit

import httpx
from pydantic import ValidationError

from .models import EvaluationRequest, Evidence, Rule

RECENT_RUNS = 5
MAX_JOBS = 100
API_VERSION = "2026-03-10"
_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
_SHA = re.compile(r"[0-9a-f]{40}")
# Explicit starter policy, not dynamically inferred from jobs that happen to exist.
# This prevents an omitted required job from disappearing from the policy.
GITHUB_RULES = [
    Rule(job="Backend Tests", label="Backend tests"),
    Rule(job="Frontend Build", label="Frontend build"),
]


class GitHubImportError(Exception):
    """Safe message and local HTTP status; never includes upstream body or token."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def normalize_repository(value: str) -> str:
    value = value.strip()
    if value.startswith("https://"):
        try:
            url = urlsplit(value)
        except ValueError:
            raise ValueError("Enter owner/repo or a GitHub.com repository URL.") from None
        if url.netloc.lower() != "github.com" or url.query or url.fragment:
            raise ValueError("Enter a GitHub.com repository root URL without query parameters.")
        value = url.path.strip("/")
        if value.endswith(".git"):
            value = value[:-4]
    if not _REPOSITORY.fullmatch(value) or value.split("/")[1] in {".", ".."}:
        raise ValueError("Enter owner/repo or a GitHub.com repository root URL.")
    return value


def normalize_workflow(value: str) -> str:
    value = value.strip()
    if re.fullmatch(r"[1-9][0-9]{0,19}", value):
        return value
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,94}\.ya?ml", value):
        return value
    raise ValueError("Enter a workflow filename such as ci.yml, or its numeric workflow ID.")


def _identifier(value):
    # GitHub IDs and attempt numbers are positive integers.
    if type(value) is not int or value <= 0:
        raise ValueError("Invalid GitHub identifier")
    return value


def _sha(value):
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise ValueError("Invalid commit SHA")
    return value


def _timestamp(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Missing timestamp timezone")
    return stamp


def _job_status(job: dict) -> str:
    if job["status"] != "completed":
        return "pending"
    result = job.get("conclusion")
    if result == "success":
        return "success"
    if result in {"skipped", "neutral"}:
        return "skipped"
    if result is None:
        return "pending"
    # Failure, cancelled, timed_out, action_required and unknown conclusions
    # must never be upgraded to success.
    return "failed"


def import_repository(project: str, branch: str, workflow: str = "ci.yml",
                      *, transport: httpx.BaseTransport | None = None) -> EvaluationRequest:
    repository = normalize_repository(project)
    workflow = normalize_workflow(workflow)
    branch = branch.strip()
    if not branch or len(branch) > 255 or any(ord(ch) < 32 or ord(ch) == 127 for ch in branch):
        raise ValueError("Enter a valid branch name.")
    token = os.getenv("MERGELENS_GITHUB_TOKEN", "").strip()
    allowed_raw = os.getenv("MERGELENS_GITHUB_REPOSITORY", "").strip()
    allowed = normalize_repository(allowed_raw) if allowed_raw else ""
    if token and not allowed:
        raise ValueError("Token-backed imports require MERGELENS_GITHUB_REPOSITORY.")
    if allowed and repository.lower() != allowed.lower():
        raise ValueError("This instance is configured for a different repository.")

    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": API_VERSION,
               "User-Agent": "MergeLens"}
    if token:
        headers["Authorization"] = "Bearer " + token
    prefix = "/repos/" + "/".join(quote(part, safe="") for part in repository.split("/"))
    branch_path = prefix + "/branches/" + quote(branch, safe="")
    runs_path = prefix + "/actions/workflows/" + quote(workflow, safe="") + "/runs"

    try:
        with httpx.Client(base_url="https://api.github.com", headers=headers, timeout=10,
                          follow_redirects=False, transport=transport) as client:
            def get(path, **params):
                response = client.get(path, params=params)
                if response.status_code == 429 or (response.status_code == 403 and (
                    response.headers.get("x-ratelimit-remaining") == "0" or response.headers.get("retry-after")
                )):
                    raise GitHubImportError("GitHub API rate limit reached. Wait before retrying.", 429)
                if response.status_code in {401, 403, 404}:
                    raise GitHubImportError("GitHub repository, branch or workflow is inaccessible. Check the name and read access.")
                response.raise_for_status()
                return response

            def branch_head():
                return _sha(get(branch_path).json()["commit"]["sha"])

            def recent_runs():
                result = get(runs_path, branch=branch, event="push", per_page=RECENT_RUNS).json()
                runs = result["workflow_runs"]
                if not isinstance(runs, list) or len(runs) > RECENT_RUNS:
                    raise ValueError("Invalid runs response")
                for run in runs:
                    _identifier(run["id"])
                    _identifier(run["run_attempt"])
                    _sha(run["head_sha"])
                    _timestamp(run["created_at"])
                    if run["head_branch"] != branch or run["event"] != "push":
                        raise ValueError("Unexpected run ref/event")
                    if run.get("head_repository") and run["head_repository"]["full_name"].lower() != repository.lower():
                        raise ValueError("Run from a different repository")
                # Keep only the newest run of this workflow for each commit,
                # never let an older same-SHA success fill a missing retry job.
                latest = {}
                for run in sorted(runs, key=lambda r: (_timestamp(r["created_at"]), r["id"]), reverse=True):
                    latest.setdefault(run["head_sha"], run)
                return list(latest.values())

            target = branch_head()
            runs = recent_runs()
            evidence = []
            for run in runs:
                run_id = run["id"]
                attempt = run["run_attempt"]
                # Pin the observed retry attempt. The generic jobs endpoint can
                # otherwise return jobs from a different attempt during a rerun.
                response = get(prefix + f"/actions/runs/{run_id}/attempts/{attempt}/jobs", per_page=MAX_JOBS)
                payload = response.json()
                jobs = payload["jobs"]
                total = payload["total_count"]
                if (not isinstance(jobs, list) or type(total) is not int or total != len(jobs)
                        or total > MAX_JOBS or "next" in response.links):
                    raise GitHubImportError("Workflow attempt exceeds the MVP job limit or was incomplete; no partial evidence imported.")
                seen_names, seen_ids = set(), set()
                for job in jobs:
                    name = job["name"]
                    job_id = _identifier(job["id"])
                    if job["run_id"] != run_id or _sha(job["head_sha"]) != run["head_sha"]:
                        raise ValueError("Job provenance does not match the workflow run")
                    if job.get("run_attempt") is not None and job["run_attempt"] != attempt:
                        raise ValueError("Job belongs to a different retry attempt")
                    if name in seen_names or job_id in seen_ids:
                        raise GitHubImportError("A workflow attempt has duplicate job names or IDs. Use distinct job names before importing.")
                    seen_names.add(name)
                    seen_ids.add(job_id)
                    status = _job_status(job)
                    completed = job.get("completed_at")
                    if status == "success" and not completed:
                        raise ValueError("Successful job has no completion timestamp")
                    stamp = completed or job.get("started_at") or run["created_at"]
                    # The job URL is constructed from verified IDs, never supplied
                    # to an outbound HTTP client.
                    evidence.append(Evidence(job=name, commit=run["head_sha"], status=status,
                        collected_at=_timestamp(stamp), pipeline_id=run_id, job_id=job_id,
                        run_attempt=attempt, url=f"https://github.com/{repository}/actions/runs/{run_id}/job/{job_id}"))

            # Detect head movement or a new run/retry while the job responses were
            # being read. This is a point-in-time snapshot, not an atomic lock.
            def fingerprint(items):
                return [(r["head_sha"], r["id"], r["run_attempt"], r.get("status"), r.get("updated_at")) for r in items]
            if branch_head() != target or fingerprint(recent_runs()) != fingerprint(runs):
                raise GitHubImportError("Branch or workflow runs changed during import. Refresh and try again.", 409)

            return EvaluationRequest(project=repository, ref=branch, target_commit=target,
                source="github", workflow=workflow, rules=GITHUB_RULES, evidence=evidence)
    except GitHubImportError:
        raise
    except ImportError:
        raise GitHubImportError("The HTTP client's proxy support is unavailable. Check the server proxy configuration.") from None
    except httpx.HTTPError:
        raise GitHubImportError("GitHub API request failed. Check network connectivity and read access.") from None
    except (KeyError, TypeError, ValueError, AttributeError, ValidationError):
        raise GitHubImportError("GitHub returned incomplete or inconsistent evidence; no partial snapshot was imported.") from None
