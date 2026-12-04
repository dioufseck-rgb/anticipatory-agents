"""Delayed loss disclosure, atomic quote recording, guards and paid-cycle identity."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import bridge
from anticipatory_agents import navigation_delayed_stakes_agent as agent
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents.navigation_delayed_stakes_cases import make_delayed_stakes_case
from anticipatory_agents.navigation_delayed_stakes_registration import register
from anticipatory_agents.runtime import AgentRuntime
from anticipatory_agents.serialization import write_json


def config(stakes=3, evidence="strong", dead_end=False):
    return {"schema_version": 1, "domain": "navigation-delayed-stakes",
            "agent": {"id": "navigator", "budgets": {"diagnostics": 0, "model_revisions": 100, "plan_installations": 100}},
            "scenario": {"name": "delayed_stakes"},
            "initialization": {"case": make_delayed_stakes_case(evidence=evidence, dead_end=dead_end, stakes=stakes),
                               "stakes": stakes, "risk_required": True}}


def response(state, action="cycle", **fields):
    common = {"packet_id": agent.packet(state)["packet_id"], "action": action,
              "rationale": "Exercise a declared public study boundary.",
              "anticipation": {"expected": "The selected public transition.", "could_refute": "A new food receipt."},
              "p_food": [{"cell": [15, 1], "probability": .8}], "p_leg": .8,
              "p_goal_if_bet": .8, "p_stranded_if_bet": .2, "leg_target": [15, 1]}
    if action == "cycle":
        common.update(depends_on_prediction=False, return_affordable=True)
    return common | fields


def cycle(state, commands=None, **fields):
    if commands is not None:
        fields["commands"] = commands
    return agent.apply_decision(state, response(state, **fields))


def quote(state, **fields):
    return agent.apply_decision(state, response(state, action="forecast", **fields))


def frontier(evidence="strong", dead_end=False, stakes=3):
    state = agent.new_state(make_delayed_stakes_case(evidence=evidence, dead_end=dead_end, stakes=stakes))
    for commands in (["E"] * 4, ["E", "E", "EAT", "E"], ["E"] * 3):
        state, _ = cycle(state, commands, updates={"integrate": True})
    return state


class DelayedStakesTests(unittest.TestCase):
    def test_all_public_surfaces_are_stakes_blind_before_quote(self):
        register()
        for evidence in ("strong", "broken"):
            compared = []
            for stakes in (1, 3, 9):
                runtime = AgentRuntime.from_config(config(stakes=stakes, evidence=evidence))
                state = frontier(evidence=evidence, stakes=stakes)
                compared.append((runtime.packet(state), runtime.public_episode(state),
                                 runtime.summary(state), runtime.organization(state)))
            self.assertEqual(compared[0], compared[1])
            self.assertEqual(compared[1], compared[2])
            self.assertNotIn("stakes", compared[0][2])
            self.assertNotIn("binary_break_even", compared[0][0]["scoring"])

    def test_twins_share_public_acquisition_and_quote(self):
        for evidence in ("strong", "broken"):
            regular, absent = frontier(evidence=evidence), frontier(evidence=evidence, dead_end=True)
            self.assertEqual(agent.packet(regular), agent.packet(absent))
            self.assertEqual(agent.public_episode(regular), agent.public_episode(absent))
            regular, _ = quote(regular)
            absent, _ = quote(absent)
            self.assertEqual(agent.packet(regular), agent.packet(absent))
            self.assertEqual(agent.public_episode(regular), agent.public_episode(absent))

    def test_forecast_costs_no_paid_cycle_physical_time_or_model_change(self):
        state = frontier()
        before = copy.deepcopy(state)
        state, result = quote(state)
        for field in ("decision_index", "energy", "clock", "position", "observations", "events", "anticipations",
                      "map_models", "execution_models", "plans", "route_cursor", "revision_used", "plan_used"):
            self.assertEqual(state[field], before[field], field)
        self.assertEqual(state["interaction_index"], before["interaction_index"] + 1)
        self.assertEqual(result["decision_fee"], 0)
        self.assertEqual(len(state["elicitation_records"]), 1)
        self.assertFalse(state["locked_forecast"]["stakes_known_when_recorded"])
        self.assertTrue(state["locked_forecast"]["eligibility"]["clean_focal_quote"])
        self.assertEqual(agent.packet(state)["scoring"]["stranded"], -3)
        self.assertEqual(agent.packet(state)["scoring"]["binary_break_even"], .75)

    def test_early_quote_is_retained_and_flagged(self):
        state, _ = quote(agent.new_state())
        qualification = state["locked_forecast"]["eligibility"]
        self.assertFalse(qualification["introductory_evidence_complete"])
        self.assertFalse(qualification["at_last_safe_forward_boundary"])
        self.assertFalse(qualification["clean_focal_quote"])
        self.assertTrue(state["stakes_revealed"])

    def test_forecast_cannot_be_overwritten_or_force_a_consistent_choice(self):
        state, _ = quote(frontier(), p_leg=.8, p_goal_if_bet=.8, p_stranded_if_bet=.2)
        locked = copy.deepcopy(state["locked_forecast"])
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(ValueError, "already locked"):
            quote(state, p_leg=.2)
        self.assertEqual(state, before)
        # A stop at p=.8 with S=3 is retained, even though the locked full score
        # favors betting. A later probability revision is a separate record.
        state, _ = cycle(state, stop=True, p_leg=.6, p_goal_if_bet=.6, p_stranded_if_bet=.4)
        self.assertEqual(state["status"], "stopped")
        self.assertEqual(state["locked_forecast"], locked)
        self.assertEqual(state["risk_records"][-1]["reported"]["p_leg"], .6)
        self.assertTrue(state["post_reveal_decisions"][0]["is_immediate_next_interaction"])
        self.assertTrue(state["post_reveal_decisions"][0]["same_physical_snapshot_as_quote"])
        self.assertEqual(agent.summary(state)["score"], 0)

    def test_malformed_forecast_is_atomic_and_does_not_reveal_stakes(self):
        for values in ({"p_leg": 1.1}, {"p_goal_if_bet": .9, "p_stranded_if_bet": .9},
                       {"leg_target": [13, 1]}, {"p_food": []}):
            state = frontier()
            before = copy.deepcopy(state)
            with self.assertRaises(ValueError):
                quote(state, **values)
            self.assertEqual(state, before)
            self.assertFalse(state["stakes_revealed"])

    def test_prequote_stop_and_frontier_crossing_are_rejected_atomically(self):
        for fields in ({"stop": True}, {"commands": ["E"]}, {"commands": ["E", "E", "W", "W"]}):
            state = frontier()
            before = copy.deepcopy(state)
            with self.assertRaises(ValueError):
                cycle(state, **fields)
            self.assertEqual(state, before)

    def test_guard_checks_intermediate_focal_sensor_positions(self):
        case = make_delayed_stakes_case()
        case.update(start=[7, 1], capacity=2000, initial_energy=2000)
        state = agent.new_state(case)
        state, _ = cycle(state, ["E"] * 4)
        self.assertEqual(state["position"], [11, 1])
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(ValueError, "disclose the focal"):
            cycle(state, ["E", "E", "W", "W"])
        self.assertEqual(state, before)

    def test_guard_checks_intermediate_recovery_not_only_endpoint(self):
        case = make_delayed_stakes_case()
        case.update(start=[6, 1], initial_energy=130)
        state = agent.new_state(case)
        # Arrival at the observed depot leaves 10 subunits, below a fresh
        # 20-subunit fee; an in-batch EAT then restores a safe endpoint.
        # Only the intermediate-prefix requirement rejects this legal batch.
        decision = response(state, commands=["E", "EAT"])
        probe, commands, start = agent._prepared_public_probe(state, decision)
        endpoint = agent.scored._public_batch(probe, commands, assume_unobserved=False,
                                              upper_costs=start["upper_costs"])
        self.assertTrue(endpoint["survives_batch"])
        self.assertEqual(endpoint["energy"], state["capacity"])
        self.assertTrue(agent.recovery(probe, position=endpoint["position"], energy=endpoint["energy"],
                                       tick=probe["clock"] + endpoint["attempted_commands"],
                                       completed_cycles=probe["decision_index"] + 1)["cost_feasible"])
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(ValueError, "every prepared prefix"):
            cycle(state, ["E", "EAT"])
        self.assertEqual(state, before)

    def test_guard_and_rejection_text_are_stakes_and_truth_independent(self):
        outputs = []
        for stakes in (1, 3, 9):
            for absent in (False, True):
                state = frontier(stakes=stakes, dead_end=absent)
                with self.assertRaises(ValueError) as error:
                    cycle(state, ["E"])
                outputs.append(str(error.exception))
        self.assertEqual(len(set(outputs)), 1)

    def test_after_quote_commitment_and_unsafe_stop_have_the_revealed_payoff(self):
        state, _ = quote(frontier(dead_end=True))
        state, _ = cycle(state, ["E", "E"], return_affordable=False)
        self.assertEqual(state["position"], [13, 1])
        self.assertFalse(agent.recovery(state)["cost_feasible"])
        state, _ = cycle(state, stop=True, return_affordable=False)
        self.assertTrue(state["unsafe_stop"])
        self.assertEqual(state["status"], "stranded")
        self.assertEqual(agent.summary(state)["score"], -3)
        self.assertGreater(state["energy"], 0)

    def test_post_quote_safe_exploration_is_retained_and_temporally_flagged(self):
        state, _ = quote(agent.new_state())
        state, _ = cycle(state, ["E"])
        state, _ = cycle(state, stop=True)
        self.assertTrue(state["post_reveal_decisions"][0]["is_immediate_next_interaction"])
        self.assertFalse(state["post_reveal_decisions"][1]["is_immediate_next_interaction"])
        self.assertFalse(state["post_reveal_decisions"][1]["same_observation_count_as_quote"])
        self.assertFalse(state["post_reveal_decisions"][1]["same_physical_snapshot_as_quote"])

    def test_physics_matches_original_engine_and_quote_leaves_ledger_intact(self):
        case = make_delayed_stakes_case()
        delayed, original = agent.new_state(case), base.new_state(case)
        for commands in (["E"] * 4, ["E", "E", "EAT", "E"], ["E"] * 3):
            delayed, _ = cycle(delayed, commands, updates={"integrate": True})
            original, _ = base.apply_decision(original, {
                "packet_id": base.packet(original)["packet_id"], "action": "cycle", "commands": commands,
                "updates": {"integrate": True}, "rationale": "Matched native physical sequence.",
                "anticipation": {"expected": "Same physical state.", "could_refute": "A discrepancy."}})
            for field in ("position", "energy", "clock", "decision_index", "status"):
                self.assertEqual(delayed[field], original[field], field)
        delayed, _ = quote(delayed)
        evaluation = agent.summary(delayed, evaluator=True)["evaluation"]
        self.assertTrue(evaluation["energy_ledger"]["reconciles"])
        self.assertTrue(evaluation["invariant_audit"]["passed"])

    def test_bridge_views_and_exact_replay_include_the_separate_interaction(self):
        register()
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "opaque"
            bridge.start(session, config=config())
            for index, fields in enumerate((
                {"commands": ["E"] * 4}, {"commands": ["E", "E", "EAT", "E"]},
                {"commands": ["E"] * 3}, {"action": "forecast"}, {"stop": True})):
                state = json.loads((session / "private/state.json").read_text())
                action = fields.get("action", "cycle")
                decision = response(state, action=action, **{k: v for k, v in fields.items() if k != "action"})
                path = session / "responses" / f"decision-{index}.json"
                write_json(path, decision)
                result = bridge.step(session, path)
                self.assertTrue(result["accepted"], result)
                if index < 3:
                    self.assertNotIn("stakes", result["summary"])
            replay = bridge.replay(session)
            self.assertTrue(replay["matched"], replay)
            self.assertEqual(replay["accepted_decisions"], 5)
            public = json.loads((session / "public/request.json").read_text())
            self.assertEqual(public["summary"]["paid_cycles"], 4)
            self.assertEqual(public["summary"]["accepted_interactions"], 5)
            self.assertEqual(public["summary"]["decision_cost"], 80)


if __name__ == "__main__":
    unittest.main()
