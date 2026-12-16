"""Pure, deterministic, fail-closed release policy evaluation."""
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import json
from .models import EvaluationRequest

def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

def digest(value):
    return sha256(canonical_json(value).encode("utf-8")).hexdigest()

def evaluate(request: EvaluationRequest, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    checks = []
    for rule in request.rules:
        candidates = [e for e in request.evidence if e.job == rule.job]
        current = [e for e in candidates if e.commit == request.target_commit]
        # Prefer evidence on the candidate SHA; use highest job ID to order GitLab
        # job attempts (a queued retry must not be hidden by an older passing job).
        ordered = sorted(current or candidates, key=lambda e: (e.job_id, e.collected_at), reverse=True)
        latest = ordered[0] if ordered else None
        if latest is None:
            status, reason = "missing", "No matching job evidence was found."
        elif latest.commit != request.target_commit:
            status, reason = "stale", "The latest available evidence belongs to a different commit."
        elif latest.collected_at > now + timedelta(minutes=5):
            status, reason = "invalid", "Evidence timestamp is unexpectedly in the future."
        elif latest.status == "failed":
            status, reason = "failed", "The latest job attempt failed."
        elif latest.status != "success":
            status, reason = "pending", "The latest job attempt has not succeeded."
        elif now - latest.collected_at > timedelta(hours=rule.max_age_hours):
            status, reason = "stale", f"Passing evidence is older than the {rule.max_age_hours}-hour policy."
        else:
            status, reason = "verified", "A successful, current and fresh job supports this check."
        checks.append({"job": rule.job, "label": rule.label, "required": rule.required,
                       "max_age_hours": rule.max_age_hours, "status": status, "reason": reason,
                       "evidence": latest.model_dump(mode="json") if latest else None})
    blockers = [c for c in checks if c["required"] and c["status"] != "verified"]
    counts = {state: sum(c["status"] == state for c in checks)
              for state in ("verified", "stale", "missing", "failed", "pending", "invalid")}
    decision = {
        "schema_version": 1,
        "evaluated_at": now.isoformat(),
        "input": request.model_dump(mode="json"),
        "verdict": "blocked" if blockers else "ready",
        "counts": counts,
        "blockers": len(blockers),
        "checks": checks,
    }
    return {**decision, "integrity_sha256": digest(decision)}

def verify_passport(passport: dict) -> bool:
    expected = passport.get("integrity_sha256")
    return isinstance(expected, str) and digest({k:v for k,v in passport.items() if k != "integrity_sha256"}) == expected
