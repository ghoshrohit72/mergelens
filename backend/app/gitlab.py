"""Bounded, read-only import for GitLab.com; disabled unless explicitly enabled."""
import os
from urllib.parse import quote
from datetime import datetime, timezone
import httpx
from .models import EvaluationRequest, Evidence
from .demo import RULES

def valid_project(project: str) -> bool:
    return bool(project) and all(part and part not in {".", ".."} and
        all(c.isascii() and (c.isalnum() or c in "_-.") for c in part)
        for part in project.split("/"))

def import_project(project: str, branch: str) -> EvaluationRequest:
    if not valid_project(project):
        raise ValueError("Use a GitLab project ID or namespace/project path.")
    allowed = os.getenv("GITLAB_PROJECT", "")
    token = os.getenv("GITLAB_TOKEN", "")
    if token and project != allowed:
        raise ValueError("Token-backed imports are restricted to GITLAB_PROJECT.")
    if allowed and allowed != project:
        raise ValueError("This instance is configured for a different project.")
    headers = {"PRIVATE-TOKEN": token} if token else {}
    prefix = "/projects/" + quote(project, safe="")
    evidence = []
    with httpx.Client(base_url="https://gitlab.com/api/v4", headers=headers,
                      timeout=10, follow_redirects=False) as client:
        def get(path, **params):
            response = client.get(path, params=params)
            response.raise_for_status()
            return response
        target = get(prefix + "/repository/branches/" + quote(branch, safe="")).json()["commit"]["id"]
        pipelines = get(prefix + "/pipelines", ref=branch, per_page=5, order_by="id", sort="desc").json()
        for pipeline in pipelines:
            response = get(prefix + f"/pipelines/{pipeline['id']}/jobs", per_page=100)
            if response.headers.get("x-next-page") or len(response.json()) >= 100:
                raise ValueError("Pipeline exceeds the MVP's 100-job import limit. Import refused.")
            for job in response.json():
                status = job["status"]
                mapping = {"success":"success", "failed":"failed", "skipped":"skipped"}
                evidence.append(Evidence(job=job["name"], commit=pipeline["sha"],
                    status=mapping.get(status, "pending"),
                    collected_at=job.get("finished_at") or job.get("started_at") or job["created_at"],
                    pipeline_id=pipeline["id"], job_id=job["id"], url=job.get("web_url")))
    return EvaluationRequest(project=project, ref=branch, target_commit=target,
        source="gitlab", rules=RULES, evidence=evidence)
