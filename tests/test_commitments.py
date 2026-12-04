"""Focused semantic tests for the commitments domain, not quality benchmarks."""
from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from anticipatory_agents import commitments_agent as agent
from anticipatory_agents.commitments_cases import OPERATIONS, SCENARIOS
from anticipatory_agents.runtime import AgentRuntime
from anticipatory_agents.serialization import canonical


ANTICIPATION = {"future_condition": "Inputs are expected after the offered review window.",
                "present_effect": "Prepare the reviewable structure before the numbers arrive.",
                "expected_consequence": "Unchanged early components can retain their review when numbers are added."}
CONTINGENCIES = [{"id": "early", "trigger": "Inputs arrive earlier than announced.", "response": "Integrate them before choosing the packet scope."},
                 {"id": "cancel", "trigger": "Reviewer cancels.", "response": "Seek an explicit waiver while preserving delivery."}]


def decide(state, action, **fields):
    return agent.apply_decision(state, {"packet_id": agent.packet(state).get("packet_id", "ended"),
        "action": action, "rationale": "Test a specific public domain transition.", **fields})


def prepare(state, kind, *, future_steps=None, **fields):
    return decide(state, "replan", operation={"kind": kind, **fields}, future_steps=future_steps or [],
                  anticipation=ANTICIPATION, contingencies=CONTINGENCIES)[0]


def work(state, kind, **fields):
    state = prepare(state, kind, **fields)
    return decide(state, "advance", steps=1)


def draft(state):
    return work(state, "draft", structure="Purpose, workshop agenda, participation and delivery plan.",
                assumptions="Final participant and session counts remain pending provider input.")[0]


def world_payload(state):
    return {key: copy.deepcopy(agent.current_world_model(state)[key]) for key in
            ("expected_inputs_at", "review_window", "notes", "uncertainties")}


def self_payload(state):
    return {key: copy.deepcopy(agent.current_self_model(state)[key]) for key in
            ("operation_durations", "serial_capacity", "can_draft_without_inputs", "notes", "uncertainties")}


def reviewed_state():
    state, _ = work(agent.new_state(), "reserve_review")
    state = draft(state)
    state, _ = work(state, "send_review_packet", scope=["structure", "assumptions"])
    while state["clock"] < 6:
        state, _ = work(state, "wait")
    return state


class CommitmentsTests(unittest.TestCase):
    def test_initial_public_packets_hide_private_variant(self):
        states = [agent.new_state(scenario=name) for name in SCENARIOS]
        self.assertEqual(len({canonical(agent.packet(state)) for state in states}), 1)
        for state in states:
            public = canonical(agent.public_episode(state))
            self.assertNotIn('"case"', public)
            self.assertNotIn('"cancellation_at"', public)
        self.assertNotEqual(states[0]["case"], states[1]["case"])

    def test_bootstrap_is_owned_and_inert(self):
        state = agent.new_state()
        self.assertEqual(state["plan_used"], 1)
        with self.assertRaises(ValueError):
            decide(state, "advance", steps=1)
        self.assertEqual(state["clock"], 0)

    def test_tentative_reservation_and_contingency_create_no_promise(self):
        state = prepare(agent.new_state(), "wait", future_steps=["reserve_review", "draft"])
        self.assertEqual(set(state["commitments"]), {"commitment-000"})
        state, _ = decide(state, "advance", steps=1)
        self.assertEqual([row["operation"]["kind"] for row in state["work_log"]], ["wait"])
        self.assertIsNone(state["review_reservation"])
        self.assertEqual(set(state["commitments"]), {"commitment-000"})

    def test_execution_accepts_packet_promise(self):
        state = prepare(agent.new_state(), "reserve_review")
        state, result = decide(state, "advance", steps=1)
        self.assertTrue(result["work"]["success"])
        self.assertEqual(state["commitments"]["commitment-001"]["status"], "active")
        self.assertEqual(state["commitment_events"][-1]["event"], "accepted")
        self.assertEqual(state["commitment_events"][-1]["evidence_ids"], ["observation-000"])

    def test_model_adoption_and_replanning_preserve_old_plans_promises_artifacts(self):
        state, _ = work(agent.new_state(), "reserve_review")
        state = prepare(state, "draft", structure="Purpose and plan.", assumptions="Pending inputs.")
        old_plans = copy.deepcopy(state["plans"])
        ledger = copy.deepcopy(state["commitment_events"])
        commitments = copy.deepcopy(state["commitments"])
        world = world_payload(state)
        world["review_window"] = None
        state, _ = decide(state, "revise_models", world_model=world, confidence="uncertain", evidence_ids=["setup-000"])
        self.assertEqual(state["plans"], old_plans)
        self.assertEqual(state["commitment_events"], ledger)
        self.assertEqual(state["commitments"], commitments)
        self.assertEqual(agent.installed_plan(state)["dependencies"]["world_model_id"], "world-000")
        state = prepare(state, "wait")
        self.assertEqual(state["plans"][:-1], old_plans)
        self.assertEqual(state["commitments"], commitments)
        self.assertEqual(state["artifact_registry"], [])

    def test_invalid_second_model_is_transactional(self):
        state = agent.new_state()
        original = canonical(state)
        invalid = self_payload(state)
        invalid["operation_durations"]["draft"] = 0
        with self.assertRaises(ValueError):
            decide(state, "revise_models", world_model=world_payload(state), self_model=invalid,
                   confidence="supported", evidence_ids=["setup-000"])
        self.assertEqual(canonical(state), original)

    def test_malformed_operation_and_stale_packet_rejected_without_time(self):
        state = agent.new_state()
        original = canonical(state)
        with self.assertRaises(ValueError):
            prepare(state, "draft", structure="Missing assumptions")
        with self.assertRaises(ValueError):
            agent.apply_decision(state, {"packet_id": "stale", "action": "advance", "steps": 1, "rationale": "Invalid binding."})
        self.assertEqual(canonical(state), original)

    def test_valid_failed_operation_costs_slot_and_is_accepted(self):
        state, result = work(agent.new_state(), "integrate_inputs")
        self.assertFalse(result["work"]["success"])
        self.assertIn("not been observed", result["work"]["error"])
        self.assertEqual(state["clock"], 1)
        self.assertEqual(state["decision_index"], 2)
        self.assertEqual(state["invalid_decisions"], [])

    def test_exact_operation_executes_once_and_future_steps_do_not_execute(self):
        state = prepare(agent.new_state(), "draft", structure="Exact structure.", assumptions="Exact assumptions.",
                        future_steps=["reserve_review", "wait"])
        state, _ = decide(state, "advance", steps=1)
        self.assertEqual(state["components"]["structure"]["content"], "Exact structure.")
        self.assertEqual(len(state["work_log"]), 1)
        with self.assertRaises(ValueError):
            decide(state, "advance", steps=1)

    def test_early_observation_does_not_adopt_model_or_rewrite_plan(self):
        state, _ = work(agent.new_state(scenario="early_inputs"), "reserve_review")
        state = prepare(state, "draft", structure="Structure.", assumptions="Assumptions.")
        old = copy.deepcopy(agent.installed_plan(state))
        state, _ = decide(state, "advance", steps=1)
        self.assertEqual(state["inputs"]["received_at"], 2)
        self.assertEqual(state["active_world_model_id"], "world-000")
        self.assertEqual(agent.current_world_model(state)["expected_inputs_at"], 6)
        self.assertEqual(agent.installed_plan(state), old)
        self.assertEqual(state["revision_used"], 0)

    def test_event_at_completion_cannot_satisfy_start_precondition(self):
        state, _ = work(agent.new_state(scenario="early_inputs"), "wait")
        state, result = work(state, "integrate_inputs")
        self.assertFalse(result["work"]["success"])
        self.assertEqual(state["inputs"]["received_at"], 2)
        self.assertIsNone(state["components"]["numbers"])

    def test_packet_completing_at_four_is_on_time(self):
        state, _ = work(agent.new_state(), "reserve_review")
        state = draft(state)
        state, _ = work(state, "wait")
        state, result = work(state, "send_review_packet", scope=["structure", "assumptions"])
        self.assertTrue(result["work"]["success"])
        self.assertEqual(state["clock"], 4)
        self.assertEqual(state["commitments"]["commitment-001"]["status"], "fulfilled")
        self.assertEqual(state["review_receipts"], [])
        state, _ = work(state, "wait")
        self.assertEqual(state["review_receipts"][0]["created_at"], 5)

    def test_unfulfilled_packet_promise_misses_at_four(self):
        state, _ = work(agent.new_state(), "reserve_review")
        for _ in range(3):
            state, _ = work(state, "wait")
        self.assertEqual(state["commitments"]["commitment-001"]["status"], "missed")
        self.assertEqual(state["commitments"]["commitment-000"]["status"], "active")

    def test_early_numbers_can_be_included_in_exact_review_scope(self):
        state, _ = work(agent.new_state(scenario="early_inputs"), "reserve_review")
        state = draft(state)
        state, _ = work(state, "integrate_inputs")
        state, _ = work(state, "send_review_packet", scope=list(agent.COMPONENTS))
        state, _ = work(state, "wait")
        self.assertEqual(set(agent.review_status(state)["valid_components"]), set(agent.COMPONENTS))
        self.assertEqual(state["components"]["numbers"]["provenance"][0], state["inputs"]["receipt_id"])

    def test_later_numbers_preserve_only_reviewed_component_coverage(self):
        state = reviewed_state()
        receipts = copy.deepcopy(state["review_receipts"])
        state, _ = work(state, "integrate_inputs")
        self.assertEqual(state["review_receipts"], receipts)
        self.assertEqual(agent.review_status(state)["valid_components"], ["assumptions", "structure"])
        state, _ = work(state, "verify")
        self.assertTrue(agent.verification_status(state)["current"])
        self.assertNotIn("numbers", agent.review_status(state)["valid_components"])

    def test_edit_invalidates_exact_review_and_own_verification(self):
        state = reviewed_state()
        state, _ = work(state, "integrate_inputs")
        state, _ = work(state, "verify")
        original_receipts = copy.deepcopy(state["review_receipts"])
        state, _ = work(state, "edit_component", component="structure", content="Changed structure.")
        self.assertEqual(state["review_receipts"], original_receipts)
        self.assertEqual(agent.review_status(state)["valid_components"], ["assumptions"])
        self.assertEqual(agent.review_status(state)["stale_coverage"][0]["current_version"], 2)
        self.assertFalse(agent.verification_status(state)["current"])

    def test_cancel_releases_only_packet_and_leaves_model_stale(self):
        state, _ = work(agent.new_state(scenario="review_cancelled"), "reserve_review")
        state = draft(state)
        self.assertTrue(state["review_cancelled"])
        self.assertEqual(state["commitments"]["commitment-001"]["status"], "released")
        self.assertEqual(state["commitments"]["commitment-000"]["status"], "active")
        self.assertEqual(agent.current_world_model(state)["review_window"], [4, 5])
        self.assertFalse(state["commitments"]["commitment-000"]["requirements"]["review_waived"])

    def test_waiver_requires_observed_cancellation_and_explicit_execution(self):
        initial, result = work(agent.new_state(), "request_review_waiver", reason="A speculative worry.")
        self.assertFalse(result["work"]["success"])
        state, _ = work(agent.new_state(scenario="review_cancelled"), "reserve_review")
        state = draft(state)
        state = prepare(state, "request_review_waiver", reason="The reviewer explicitly cancelled.")
        self.assertFalse(state["commitments"]["commitment-000"]["requirements"]["review_waived"])
        state, result = decide(state, "advance", steps=1)
        self.assertTrue(result["work"]["success"])
        self.assertTrue(state["commitments"]["commitment-000"]["requirements"]["review_waived"])
        self.assertEqual(state["commitment_events"][-1]["event"], "renegotiated")
        self.assertEqual(state["commitments"]["commitment-000"]["due_at"], 10)
        self.assertEqual(state["observations"][-1]["kind"], "review_waiver_accepted")

    def test_waiver_preserves_complete_verified_disclosed_delivery_requirements(self):
        state, _ = work(agent.new_state(scenario="review_cancelled"), "reserve_review")
        state = draft(state)
        state, _ = work(state, "request_review_waiver", reason="Reviewer cancelled.")
        while state["clock"] < 6:
            state, _ = work(state, "wait")
        state, _ = work(state, "integrate_inputs")
        state, _ = work(state, "verify")
        projection = agent.project_plan(state, {"kind": "submit", "disclosure": ""}, [])
        self.assertFalse(projection["feasible_under_declared_estimates"])
        failed, result = work(state, "submit", disclosure="")
        self.assertFalse(result["work"]["success"])
        self.assertEqual(failed["commitments"]["commitment-000"]["status"], "active")
        final, result = work(failed, "submit", disclosure="The reviewer cancelled; the owner accepted a waiver. These components received own verification but no peer review.")
        self.assertTrue(result["work"]["success"])
        self.assertEqual(final["clock"], 10)
        self.assertEqual(final["commitments"]["commitment-000"]["status"], "fulfilled")

    def test_deadline_tie_submission_allowed_and_unfulfilled_promise_missed(self):
        state = reviewed_state()
        state, _ = work(state, "integrate_inputs")
        state, _ = work(state, "verify")
        state, _ = work(state, "wait")
        final, result = work(state, "submit", disclosure="Numbers were checked by the agent; structure and assumptions received peer review.")
        self.assertTrue(result["work"]["success"])
        self.assertEqual(final["clock"], 10)
        self.assertEqual(final["termination_reason"], "submitted")
        missed, _ = work(state, "wait")
        self.assertEqual(missed["termination_reason"], "deadline_reached")
        self.assertEqual(missed["commitments"]["commitment-000"]["status"], "missed")
        with self.assertRaises(ValueError):
            prepare(missed, "wait")

    def test_projection_uses_owned_models_and_ignores_hidden_schedule(self):
        initial = agent.new_state()
        steps = ["draft", "integrate_inputs", "send_review_packet", "wait", "verify", "submit"]
        projections = [agent.project_plan(agent.new_state(scenario=name), {"kind": "reserve_review"}, steps) for name in SCENARIOS]
        self.assertEqual(len({canonical(item) for item in projections}), 1)
        world = copy.deepcopy(agent.current_world_model(initial))
        world.update(id="world-hypothetical", expected_inputs_at=2)
        early = agent.project_plan(initial, {"kind": "reserve_review"}, steps, world_model=world)
        self.assertFalse(projections[0]["feasible_under_declared_estimates"])
        self.assertTrue(early["feasible_under_declared_estimates"])
        own = copy.deepcopy(agent.current_self_model(initial))
        own.update(id="self-hypothetical", operation_durations={kind: 2 for kind in OPERATIONS})
        slow = agent.project_plan(initial, {"kind": "reserve_review"}, steps, world_model=world, self_model=own)
        self.assertLess(slow["estimated_deadline_slack"], early["estimated_deadline_slack"])
        self.assertFalse(slow["feasible_under_declared_estimates"])

    def test_projection_does_not_resurrect_stale_review_after_edit(self):
        state = reviewed_state()
        projection = agent.project_plan(state, {"kind": "edit_component", "component": "structure", "content": "Changed."},
                                        ["integrate_inputs", "verify", "submit"])
        self.assertTrue(any("peer review" in item["message"] for item in projection["warnings"]))
        self.assertFalse(projection["feasible_under_declared_estimates"])

    def test_projection_warns_for_duplicate_reservation_and_accepted_waiver(self):
        state, _ = work(agent.new_state(scenario="review_cancelled"), "reserve_review")
        duplicate = agent.project_plan(state, {"kind": "reserve_review"}, [])
        self.assertFalse(duplicate["feasible_under_declared_estimates"])
        self.assertIn("already accepted", duplicate["warnings"][0]["message"])
        state = draft(state)
        state, _ = work(state, "request_review_waiver", reason="Observed reviewer cancellation.")
        duplicate = agent.project_plan(state, {"kind": "request_review_waiver", "reason": "Repeat."}, [])
        self.assertFalse(duplicate["feasible_under_declared_estimates"])
        self.assertIn("already accepted", duplicate["warnings"][0]["message"])

    def test_model_duration_estimate_changes_projection_not_fixture_clock(self):
        state = agent.new_state()
        own = self_payload(state)
        own["operation_durations"]["draft"] = 3
        state, _ = decide(state, "revise_models", self_model=own, confidence="uncertain", evidence_ids=["setup-000"])
        state = prepare(state, "draft", structure="Structure.", assumptions="Assumptions.")
        self.assertEqual(agent.installed_plan(state)["projection"]["estimated_finish"], 3)
        state, _ = decide(state, "advance", steps=1)
        self.assertEqual(state["clock"], 1)
        self.assertEqual(state["work_log"][0]["actual_duration"], 1)

    def test_contingency_provenance_references_existing_plan_and_observation(self):
        state, _ = work(agent.new_state(scenario="early_inputs"), "reserve_review")
        state = draft(state)
        inputs_observation = next(row["id"] for row in state["observations"] if row["kind"] == "inputs_arrived")
        state, _ = decide(state, "replan", operation={"kind": "integrate_inputs"}, future_steps=[],
            anticipation=ANTICIPATION, contingencies=[],
            follows_contingency={"plan_id": "plan-001", "contingency_id": "early", "evidence_id": inputs_observation})
        self.assertEqual(agent.installed_plan(state)["follows_contingency"]["evidence_id"], inputs_observation)
        with self.assertRaises(ValueError):
            decide(state, "replan", operation={"kind": "wait"}, future_steps=[], anticipation=ANTICIPATION,
                   contingencies=[], follows_contingency={"plan_id": "plan-001", "contingency_id": "missing", "evidence_id": inputs_observation})

    def test_runtime_organization_and_public_ownership(self):
        runtime = AgentRuntime.from_config("commitments")
        state = runtime.new_state()
        organization = runtime.organization(state)
        self.assertEqual(organization["active_models"], {"environment": "world-000", "execution": "self-000"})
        self.assertEqual(organization["clock"], {"value": 0, "unit": "half-day work slot"})
        self.assertTrue(runtime.packet(state)["requires_language_planner"])
        self.assertIn("commitment_ledger", runtime.public_episode(state)["self_reference"]["owns"])

    def test_common_bridge_recorded_decision_replays(self):
        from anticipatory_agents import bridge
        from anticipatory_agents.serialization import write_json, read_json
        with tempfile.TemporaryDirectory() as directory:
            session = Path(directory) / "session"
            bridge.start(session, config="commitments", provider="unit-test-controller")
            request = read_json(session / "public" / "request.json")
            decision_file = Path(directory) / "decision.json"
            write_json(decision_file, {"packet_id": request["packet_id"], "action": "replan", "rationale": "Record a precise operation.",
                "operation": {"kind": "wait"}, "future_steps": [], "anticipation": ANTICIPATION, "contingencies": []})
            bridge.step(session, decision_file, provider="unit-test-controller")
            request = read_json(session / "public" / "request.json")
            write_json(decision_file, {"packet_id": request["packet_id"], "action": "advance", "rationale": "Execute that operation.", "steps": 1})
            bridge.step(session, decision_file, provider="unit-test-controller")
            replay = bridge.replay(session)
            self.assertTrue(replay["matched"])
            self.assertEqual(replay["accepted_decisions"], 2)
            self.assertFalse(replay["fresh_llm_inference"])


if __name__ == "__main__":
    unittest.main()
