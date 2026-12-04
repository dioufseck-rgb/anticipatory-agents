"""Behavioral contract tests for the reflective agent runtime.

These are architecture tests with explicit decisions, not LLM evaluations.  The
world is the independent source of observations, including all diagnostic
evidence used for revisions below.
"""

import copy
import json
import unittest

from anticipatory_agents.reflective_agent import (
    advance,
    initialize,
    public_episode,
    public_packet,
    public_summary,
)
from anticipatory_agents.reflective_models import make_registry, model_refs
from anticipatory_agents.reflective_world import ReflectiveWorld, make_cases


class ReflectiveAgentTests(unittest.TestCase):
    AGENT = "test-agent"

    def case(self, name="nominal"):
        return next(case for case in make_cases() if case["case_id"] == name)

    def state(self, name="nominal", *, registry=None):
        return initialize(self.case(name), agent_id=self.AGENT, registry=registry)

    def decision(self, state, action, **extra):
        packet = public_packet(state)
        decision = {
            "packet_id": packet["packet_id"],
            "action": action,
            "rationale": "Use the current explicit model and recorded observations.",
            "model_refs": copy.deepcopy(packet["model_refs"]),
            "self_assessment": {
                "held_models": list(packet["model_refs"].values()),
                "decision_dependencies": ["self_parameters.unit_cost", "environment_parameters.demand"],
                "possible_error": "Either model may be outdated; a diagnosis is a dated observation.",
            },
            "hypotheses": [],
        }
        decision.update(extra)
        return decision

    def step(self, state, action, **extra):
        return advance(state, self.decision(state, action, **extra), source={"kind": "scripted-test"})

    def revision(self, state, **changed):
        return {
            **changed,
            "evidence_ids": [item["evidence_id"] for item in state["evidence"]
                             if item["action"] in ("reference", "inspect")],
            "explanation": "Correct my held beliefs using these executed diagnostic measurements.",
        }

    def branch(self, *, field="measurement.demand", value=2, expected=None,
               next_action="revise", within=2):
        return {
            "when": {"field": field, "min": value, "max": value},
            "expected_revision": {"environment_parameters": {"demand": 2}} if expected is None else expected,
            "next_action": next_action,
            "within_decisions": within,
        }

    def assert_private_absent(self, value):
        forbidden = {"case", "case_id", "family", "actual_unit_cost", "actual_demand",
                     "actual_interaction", "actual_extra_cost", "unclamped_energy_after",
                     "private_steps", "hidden_schedules"}
        if isinstance(value, dict):
            self.assertFalse(forbidden.intersection(value), forbidden.intersection(value))
            # A unit/demand estimate or measured value is public; its private
            # scheduled sequence must never be passed to a controller.
            for key in ("unit_cost", "demand", "interaction"):
                if key in value:
                    self.assertNotIsInstance(value[key], list)
            for item in value.values():
                self.assert_private_absent(item)
        elif isinstance(value, list):
            for item in value:
                self.assert_private_absent(item)

    def test_public_packets_and_reflection_do_not_expose_evaluator_state(self):
        for case in make_cases():
            with self.subTest(case=case["case_id"]):
                state = initialize(case, agent_id=self.AGENT)
                private = copy.deepcopy(state["world"])
                self.assert_private_absent(public_packet(state))
                reflected = self.step(state, "reflect")
                self.assert_private_absent(public_packet(reflected))
                self.assert_private_absent(public_episode(reflected))
                self.assertEqual(state["world"], private)
                self.assertNotIn(case["case_id"], json.dumps(public_packet(reflected)))

    def test_observationally_equivalent_worlds_remain_indistinguishable(self):
        left = self.state("ambiguous_self")
        right = self.state("ambiguous_environment")
        self.assertNotEqual(left["world"]["case"], right["world"]["case"])
        for action in ("work", "charge", "reflect", "idle", "work"):
            self.assertEqual(public_packet(left), public_packet(right))
            left = self.step(left, action)
            right = self.step(right, action)
            self.assertEqual(public_episode(left), public_episode(right))

    def test_successful_decisions_leave_all_supplied_objects_unchanged(self):
        state = self.state()
        decision = self.decision(state, "work")
        source = {"kind": "scripted-test", "metadata": {"trial": "immutability"}}
        original = copy.deepcopy((state, decision, source))
        result = advance(state, decision, source=source)
        self.assertEqual((state, decision, source), original)
        self.assertEqual(result["events"][0]["receipt"]["observed_extra_cost"], 3)
        # A later caller modifying its proposal cannot rewrite the audit event.
        decision["self_assessment"]["decision_dependencies"].append("changed afterwards")
        source["metadata"]["trial"] = "changed afterwards"
        self.assertEqual(result["events"][0]["decision"], original[1])
        self.assertEqual(result["events"][0]["source"], original[2])

    def test_rejected_revision_is_atomic_and_does_not_advance_world(self):
        state = self.step(self.state("self_changed"), "reference")
        proposal = self.revision(state, self_parameters={"unit_cost": 4})
        decision = self.decision(state, "revise", revision=proposal)
        original = copy.deepcopy((state, decision))
        with self.assertRaises(ValueError):
            advance(state, decision)
        self.assertEqual((state, decision), original)
        self.assertEqual(ReflectiveWorld.from_snapshot(state["world"]).t, 1)
        self.assertEqual(state["registry"]["self_parameters"]["unit_cost"], 3)

    def test_decisions_bind_to_owner_current_models_and_current_packet(self):
        state = self.state()
        for owner_mutation in ("model_refs", "held_models"):
            with self.subTest(owner_mutation=owner_mutation):
                decision = self.decision(state, "work")
                if owner_mutation == "model_refs":
                    decision["model_refs"] = {"self": "other/self@1", "environment": "other/environment@1"}
                else:
                    decision["self_assessment"]["held_models"] = ["other/self@1", "other/environment@1"]
                original = copy.deepcopy(state)
                with self.assertRaises(ValueError):
                    advance(state, decision)
                self.assertEqual(state, original)
        stale_packet_decision = self.decision(state, "work")
        later = self.step(state, "inspect")
        self.assertEqual(model_refs(state["registry"]), model_refs(later["registry"]))
        with self.assertRaises(ValueError):
            advance(later, stale_packet_decision)
        diagnosed = self.step(self.state("environment_changed"), "inspect")
        old_refs = model_refs(diagnosed["registry"])
        revised = self.step(diagnosed, "revise", revision=self.revision(
            diagnosed, environment_parameters={"demand": 2}))
        decision = self.decision(revised, "work")
        decision["model_refs"] = old_refs
        decision["self_assessment"]["held_models"] = list(old_refs.values())
        with self.assertRaises(ValueError):
            advance(revised, decision)
        with self.assertRaises(ValueError):
            initialize(self.case(), agent_id=self.AGENT, registry=make_registry("another-owner"))

    def test_hypothesis_cannot_turn_invented_evidence_into_support(self):
        state = self.step(self.state(), "inspect")
        decision = self.decision(state, "work", hypotheses=[{
            "locus": "self", "claim": "My efficiency has degraded.",
            "evidence_ids": ["receipt-not-executed"], "status": "supported",
        }])
        original = copy.deepcopy((state, decision))
        with self.assertRaises(ValueError):
            advance(state, decision)
        self.assertEqual((state, decision), original)

    def test_model_adoption_requires_a_paid_revision_action(self):
        state = self.step(self.state("self_changed"), "reference")
        revision = self.revision(state, self_parameters={"unit_cost": 5})
        before = ReflectiveWorld.from_snapshot(state["world"]).observe()
        for action in ("work", "reflect", "charge"):
            with self.subTest(action=action):
                with self.assertRaises(ValueError):
                    advance(state, self.decision(state, action, revision=revision))
        revised = self.step(state, "revise", revision=revision)
        after = ReflectiveWorld.from_snapshot(revised["world"]).observe()
        self.assertEqual(after["t"], before["t"] + 1)
        self.assertEqual(after["energy"], before["energy"] - before["base_cost"])
        self.assertEqual(after["completed_work"], before["completed_work"])
        self.assertEqual(revised["events"][-1]["revision_event"]["status"], "adopted")
        self.assertEqual(state["registry"]["self_parameters"]["unit_cost"], 3)

    def test_stale_self_and_environment_beliefs_are_repaired_in_an_unchanged_world(self):
        registry = make_registry(self.AGENT, unit_cost=6, demand=2)
        state = self.state(registry=registry)
        before_refs = model_refs(state["registry"])
        state = self.step(state, "reference")
        state = self.step(state, "inspect")
        self.assertEqual(state["evidence"][0]["measurement"]["unit_cost"], 3)
        self.assertEqual(state["evidence"][1]["measurement"]["demand"], 1)
        revised = self.step(state, "revise", revision=self.revision(
            state, self_parameters={"unit_cost": 3}, environment_parameters={"demand": 1}))
        self.assertEqual(revised["world"]["case"], state["world"]["case"])
        self.assertNotEqual(model_refs(revised["registry"]), before_refs)
        worked = self.step(revised, "work")
        event = worked["events"][-1]
        self.assertEqual(event["prediction"]["extra_cost"], 3)
        self.assertEqual(event["receipt"]["observed_extra_cost"], 3)
        self.assertEqual(event["prediction_absolute_error"], 0)
        self.assertEqual(registry["self_parameters"]["unit_cost"], 6)
        self.assertEqual(registry["environment_parameters"]["demand"], 2)

    def test_model_correction_never_rewrites_an_earlier_prediction(self):
        state = self.step(self.state("self_changed"), "work")
        first_event = copy.deepcopy(state["events"][0])
        first_model = copy.deepcopy(state["registry"]["history"][0])
        self.assertEqual(first_event["prediction"]["extra_cost"], 3)
        self.assertEqual(first_event["receipt"]["observed_extra_cost"], 5)
        self.assertEqual(public_packet(state)["planning_state"]["precautionary_extra_work_cost"], 5)
        state = self.step(state, "reference")
        state = self.step(state, "revise", revision=self.revision(state, self_parameters={"unit_cost": 5}))
        state = self.step(state, "charge")
        state = self.step(state, "work")
        self.assertEqual(state["events"][0], first_event)
        self.assertEqual(state["registry"]["history"][0], first_model)
        self.assertEqual(state["events"][-1]["prediction"]["extra_cost"], 5)
        self.assertEqual(state["events"][-1]["prediction_absolute_error"], 0)
        self.assertEqual(first_event["prediction_absolute_error"], 2)

    def test_introspection_represents_the_whole_model_using_agent_with_finite_references(self):
        state = self.step(self.state(), "work")
        reflected = self.step(state, "reflect")
        introspection = reflected["events"][-1]["receipt"]["introspection"]
        graph = introspection["self_graph"]
        refs = model_refs(state["registry"])
        nodes = {node["id"]: node for node in graph["nodes"]}
        edges = {(edge["source"], edge["target"], edge["relation"]) for edge in graph["edges"]}
        controller = reflected["controller"]["id"]
        for identifier in (refs["self"], refs["environment"], controller):
            self.assertEqual(nodes[identifier]["owner"], self.AGENT)
            self.assertIn((self.AGENT, identifier, "contains"), edges)
        self.assertIn((refs["self"], refs["self"], "represents_own_model_role"), edges)
        self.assertIn((refs["self"], refs["environment"], "represents_owned_model"), edges)
        self.assertIn((refs["self"], controller, "represents_modeling_process"), edges)
        for identifier in refs.values():
            self.assertIn((controller, identifier, "uses"), edges)
            self.assertIn((controller, identifier, "revises"), edges)
        self.assertEqual(introspection["model_history"], state["registry"]["history"])
        prior = introspection["prior_decision_dependencies"][0]
        self.assertEqual(prior["prediction"], state["events"][0]["prediction"])
        self.assertEqual(prior["receipt_id"], state["events"][0]["receipt"]["evidence_id"])
        self.assert_private_absent(introspection)
        self.assertIsInstance(json.dumps(graph, allow_nan=False), str)

    def test_anticipation_is_fulfilled_only_by_a_later_chosen_revision(self):
        before = self.state("environment_changed")
        anticipated = self.branch(within=1)
        after_probe = self.step(before, "inspect", anticipated_updates=[anticipated])
        self.assertEqual(after_probe["commitments"][0]["status"], "pending")
        self.assertEqual(after_probe["registry"]["environment_parameters"]["demand"], 1)
        after_revision = self.step(after_probe, "revise", revision=self.revision(
            after_probe, environment_parameters={"demand": 2}))
        self.assertEqual(after_revision["commitments"][0]["status"], "fulfilled")
        self.assertEqual(after_revision["commitments"][0]["branch"], anticipated)
        self.assertEqual(after_probe["commitments"][0]["status"], "pending")

    def test_wrong_self_prediction_is_scored_and_never_forced_on_the_agent(self):
        before = self.state("environment_changed")
        predicted = self.branch(expected={"environment_parameters": {"demand": 1.5}}, within=1)
        state = self.step(before, "inspect", anticipated_updates=[predicted])
        # The correct revision conflicts with the prospective prediction, and
        # must still be adopted because predictions are not runtime commands.
        state = self.step(state, "revise", revision=self.revision(
            state, environment_parameters={"demand": 2}))
        self.assertEqual(state["registry"]["environment_parameters"]["demand"], 2)
        self.assertEqual(state["events"][-1]["revision_event"]["status"], "adopted")
        self.assertEqual(state["commitments"][0]["status"], "contradicted")
        self.assertEqual(state["commitments"][0]["branch"], predicted)
        # A different next action is permitted as well, even when the later
        # model revision eventually agrees with the original prediction.
        state = self.step(before, "inspect", anticipated_updates=[self.branch()])
        state = self.step(state, "charge")
        state = self.step(state, "revise", revision=self.revision(
            state, environment_parameters={"demand": 2}))
        self.assertEqual(state["commitments"][0]["observed_next_action"], "charge")
        self.assertEqual(state["commitments"][0]["status"], "contradicted")

    def test_nonactivated_anticipation_is_not_counted_as_a_failed_prediction(self):
        state = self.step(self.state("environment_changed"), "inspect", anticipated_updates=[
            self.branch(value=1, next_action="work", within=1)])
        state = self.step(state, "charge")
        commitment = state["commitments"][0]
        self.assertEqual(commitment["trigger_value"], 2)
        self.assertEqual(commitment["status"], "condition_not_activated")
        self.assertIsNone(commitment["next_action_match"])
        self.assertNotIn("contradicted", public_summary(state)["anticipations"])

    def test_anticipation_without_a_following_decision_is_censored_at_termination(self):
        state = self.state()
        for _ in range(self.case()["horizon"] - 1):
            state = self.step(state, "charge")
        state = self.step(state, "inspect", anticipated_updates=[self.branch(value=1)])
        self.assertTrue(state["finished"])
        self.assertEqual(state["commitments"][0]["status"], "censored_by_termination")
        self.assertIsNone(state["commitments"][0]["next_action_match"])
        self.assertEqual(public_packet(state)["done"], True)
        self.assert_private_absent(public_packet(state))

    def test_anticipation_deadline_allows_a_delayed_revision_but_not_indefinite_credit(self):
        first = self.step(self.state("environment_changed"), "inspect", anticipated_updates=[
            self.branch(next_action="charge", within=2)])
        second = self.step(first, "charge")
        self.assertEqual(second["commitments"][0]["status"], "pending")
        revised = self.step(second, "revise", revision=self.revision(
            second, environment_parameters={"demand": 2}))
        self.assertEqual(revised["commitments"][0]["status"], "fulfilled")
        missed = self.step(second, "work")
        self.assertEqual(missed["commitments"][0]["status"], "contradicted")
        late = self.step(missed, "revise", revision=self.revision(
            missed, environment_parameters={"demand": 2}))
        self.assertEqual(late["commitments"][0]["status"], "contradicted")


if __name__ == "__main__":
    unittest.main()
