"""Checks against fabricated conclusions and lost provenance in the report."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from scripts.report_commitments import audit_session, build_report, review_scope


class CommitmentsReportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("/example")
        self.episode_path = self.root / "public/episode.json"

    def audit(self, episode=None, attempts=None, done=False, replay=None):
        result = audit_session(episode or {}, attempts or [], {"done": done},
                               self.episode_path, self.root, replay or {"verified": False})
        return {row["id"]: row for row in result["checks"]}

    def attempt(self, action, before, after, *, number=0, extra=None):
        return {"accepted": True, "path": self.root / f"transcript/attempt-{number:06d}",
                "request": before, "after": after,
                "decision": {"action": action, **(extra or {})}}

    def test_missing_trace_never_demonstrates_a_check(self):
        checks = self.audit()
        self.assertTrue(all(row["status"] == "not_demonstrated" for row in checks.values()))

    def test_replanning_cannot_be_called_preservation_when_ledger_changes(self):
        before = {"commitments": {"c1": {"status": "active"}}, "commitment_events": []}
        after = {"commitments": {"c1": {"status": "released"}}, "commitment_events": []}
        checks = self.audit({"commitments": after["commitments"]}, [self.attempt("replan", before, after)])
        self.assertEqual(checks["commitment_separation"]["status"], "not_demonstrated")
        self.assertIn("1 observed", checks["commitment_separation"]["explanation"])

    def test_continuation_needs_prior_contingency_and_observed_evidence(self):
        original = {"id": "p1", "contingencies": [{"id": "early", "trigger": "inputs", "response": "integrate"}]}
        next_plan = {"id": "p2", "follows_contingency": {
            "plan_id": "p1", "contingency_id": "early", "evidence_id": "unseen"}}
        before = {"observations": [{"id": "seen"}], "installed_plan": original}
        after = {"installed_plan": next_plan}
        checks = self.audit({"plans": [original, next_plan]}, [self.attempt("replan", before, after)])
        self.assertEqual(checks["conditional_branch"]["status"], "not_demonstrated")
        next_plan["follows_contingency"]["evidence_id"] = "seen"
        checks = self.audit({"plans": [original, next_plan]}, [self.attempt("replan", before, after)])
        self.assertEqual(checks["conditional_branch"]["status"], "demonstrated")

    def test_review_of_old_components_does_not_cover_new_numbers(self):
        episode = {"components": {"structure": {"version": 1}, "assumptions": {"version": 2}, "numbers": {"version": 1}}}
        reviews = [{"id": "r1", "component_versions": {"structure": 1, "assumptions": 1}}]
        status, text, refs = review_scope(episode, reviews, self.episode_path, self.root)
        self.assertEqual(status, "demonstrated")
        self.assertEqual(refs[0]["still_covered"], ["structure"])
        self.assertEqual(set(refs[0]["not_covered"]), {"assumptions", "numbers"})

    def test_correction_needs_new_evidence_and_an_executed_dependent_plan(self):
        initial = {"observations": [{"id": "setup"}], "owned_world_model": {"id": "w0"},
                   "owned_self_model": {"id": "s0"}, "installed_plan": {"id": "p0"}}
        before = {**initial, "observations": [{"id": "setup"}, {"id": "arrival"}]}
        after = {**before, "owned_world_model": {"id": "w1"}}
        wait = self.attempt("advance", initial, before)
        revision = self.attempt("revise_models", before, after, number=1, extra={"evidence_ids": ["arrival"]})
        episode = {"world_models": [{"id": "w0"}, {"id": "w1"}], "self_models": [{"id": "s0"}],
                   "plans": [{"id": "p1", "dependencies": {"world_model_id": "w1", "execution_model_id": "s0"}}],
                   "work_log": [{"id": "work1", "plan_id": "p1"}]}
        checks = self.audit(episode, [wait, revision])
        self.assertEqual(checks["correction_provenance"]["status"], "demonstrated")
        revision["decision"]["evidence_ids"] = ["setup"]
        checks = self.audit(episode, [wait, revision])
        self.assertEqual(checks["correction_provenance"]["status"], "represented")

    def test_missing_sessions_are_visible_and_untrusted_text_is_escaped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            study = {"sessions": [{"scenario": scenario, "path": "session-" + str(i)} for i, scenario in enumerate(("normal", "early_inputs", "review_cancelled"))]}
            (root / "study.json").write_text(json.dumps(study), encoding="utf-8")
            public = root / "session-0/public"
            public.mkdir(parents=True)
            (public / "episode.json").write_text(json.dumps({"task": "<script>alert('unsafe')</script>"}), encoding="utf-8")
            (public / "request.json").write_text(json.dumps({"done": False}), encoding="utf-8")
            (public / "organization.json").write_text("{}", encoding="utf-8")
            report = build_report(root, root / "report", verify_replay=False)
            self.assertFalse(any(s["done"] for s in report["sessions"]))
            self.assertTrue(report["sessions"][1]["issues"])
            rendered = (root / "report/index.html").read_text(encoding="utf-8")
            self.assertNotIn("<script>", rendered)
            self.assertIn("&lt;script&gt;", rendered)
            self.assertIn("Unfinished or missing", rendered)


if __name__ == "__main__":
    unittest.main()
