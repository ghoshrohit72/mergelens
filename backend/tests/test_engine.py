import unittest
from datetime import datetime, timezone, timedelta
from pydantic import ValidationError
from app.demo import scenario, CANDIDATE
from app.engine import evaluate, verify_passport

class EngineTests(unittest.TestCase):
    def test_drift_blocks(self):
        p = evaluate(scenario("drift"))
        self.assertEqual(p["verdict"], "blocked")
        self.assertEqual(p["blockers"], 2)
        self.assertEqual(p["counts"]["stale"], 1)
        self.assertEqual(p["counts"]["missing"], 1)

    def test_clean_release(self):
        p = evaluate(scenario("ready"))
        self.assertEqual(p["verdict"], "ready")
        self.assertEqual(p["counts"]["verified"], 6)

    def test_failure_not_hidden_by_old_success(self):
        p = evaluate(scenario("failed"))
        self.assertEqual(p["blockers"], 1)
        self.assertEqual(p["counts"]["failed"], 1)

    def test_optional_failure_does_not_block(self):
        b = scenario("ready")
        for e in b.evidence:
            if e.job == "accessibility" and e.commit == CANDIDATE:
                e.status = "failed"
        self.assertEqual(evaluate(b)["verdict"], "ready")

    def test_retry_pending_blocks_old_success(self):
        b = scenario("ready")
        old = next(e for e in b.evidence if e.job == "unit-tests" and e.commit == CANDIDATE)
        b.evidence.append(old.model_copy(update={"job_id": 999, "status": "pending"}))
        p = evaluate(b)
        self.assertEqual(p["counts"]["pending"], 1)
        self.assertEqual(p["verdict"], "blocked")

    def test_stale_age(self):
        b = scenario("ready")
        for e in b.evidence:
            if e.job == "unit-tests" and e.commit == CANDIDATE:
                e.collected_at = datetime.now(timezone.utc)-timedelta(hours=25)
        self.assertEqual(evaluate(b)["checks"][0]["status"], "stale")

    def test_future_timestamp_invalid(self):
        b = scenario("ready")
        for e in b.evidence:
            if e.job == "unit-tests" and e.commit == CANDIDATE:
                e.collected_at = datetime.now(timezone.utc)+timedelta(minutes=10)
        self.assertEqual(evaluate(b)["checks"][0]["status"], "invalid")

    def test_passport_tamper_detection(self):
        p = evaluate(scenario("ready"))
        self.assertTrue(verify_passport(p))
        p["verdict"] = "blocked"
        self.assertFalse(verify_passport(p))

    def test_determinism(self):
        b = scenario("ready")
        now = datetime.now(timezone.utc)
        self.assertEqual(evaluate(b,now),evaluate(b,now))

    def test_empty_mandatory_rules_rejected(self):
        from app.models import EvaluationRequest
        b = scenario("ready").model_dump()
        for r in b["rules"]:
            r["required"] = False
        with self.assertRaises(ValidationError):
            EvaluationRequest.model_validate(b)

    def test_duplicate_rules_rejected(self):
        from app.models import EvaluationRequest
        b = scenario("ready").model_dump()
        b["rules"].append(b["rules"][0])
        with self.assertRaises(ValidationError):
            EvaluationRequest.model_validate(b)

if __name__ == "__main__":
    unittest.main()
