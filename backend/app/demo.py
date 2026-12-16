from datetime import datetime, timedelta, timezone
from .models import EvaluationRequest, Evidence, Rule

BASELINE = "b3d8a17" + "1" * 33
CANDIDATE = "e72fc91" + "2" * 33
RULES = [
    Rule(job="unit-tests", label="Unit tests", max_age_hours=24),
    Rule(job="integration-tests", label="Integration tests", max_age_hours=24),
    Rule(job="security-scan", label="Security scan", max_age_hours=24),
    Rule(job="db-migration", label="Database migration", max_age_hours=48),
    Rule(job="build-image", label="Container build", max_age_hours=24),
    Rule(job="accessibility", label="Accessibility audit", required=False, max_age_hours=48),
]

def scenario(name: str) -> EvaluationRequest:
    now = datetime.now(timezone.utc)
    rows = []
    def add(job, commit, status, age, job_id, pipeline):
        rows.append(Evidence(job=job, commit=commit, status=status,
            collected_at=now-timedelta(minutes=age), pipeline_id=pipeline, job_id=job_id))
    for i, rule in enumerate(RULES):
        add(rule.job, BASELINE, "success", 180+i, 100+i, 441)
    for i, rule in enumerate(RULES):
        if name == "drift" and rule.job in {"security-scan","db-migration"}:
            # Historical migration evidence removed to demonstrate a missing check.
            if rule.job == "db-migration":
                rows[:] = [r for r in rows if r.job != rule.job]
            continue
        status = "failed" if name == "failed" and rule.job == "integration-tests" else "success"
        add(rule.job, CANDIDATE, status, 11+i, 200+i, 442)
    return EvaluationRequest(project="demo / orbit-api", ref="main", target_commit=CANDIDATE,
        source="synthetic", rules=RULES, evidence=rows)

SCENARIOS = {
    "drift": {"title":"Evidence drift", "description":"A newer commit has a stale security scan and no migration verification."},
    "ready": {"title":"Release ready", "description":"All required jobs pass on the target commit."},
    "failed": {"title":"Failed integration", "description":"The newest integration job failed despite an older passing run."},
}
