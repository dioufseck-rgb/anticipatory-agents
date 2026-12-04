"""Checks that comparison policies and controlled interventions are interpretable."""

from copy import deepcopy
from unittest import mock
import unittest

from anticipatory_agents.reflective_agent import initialize, public_packet, public_episode
from anticipatory_agents.reflective_experiments import (
    baseline_decision, make_trials, run_baselines, run_trial,
)
from anticipatory_agents.reflective_models import make_registry
from anticipatory_agents.reflective_world import ReflectiveWorld


def trials_by_id():
    return {trial["trial_id"]: trial for trial in make_trials()}


def initial_packet(trial, agent_id="test-agent"):
    registry = make_registry(agent_id, unit_cost=trial["initial_unit_cost"],
                             demand=trial["initial_demand"])
    return public_packet(initialize(trial["case"], agent_id=agent_id,
                                    registry=registry,
                                    initial_evidence=trial["initial_evidence"]))


class TrialDesignTests(unittest.TestCase):
    def test_belief_pair_holds_world_and_prior_observations_fixed(self):
        trials = trials_by_id()
        consistent, stale = trials["belief_consistent"], trials["belief_stale"]
        self.assertEqual(consistent["case"], stale["case"])
        self.assertEqual(consistent["initial_evidence"], stale["initial_evidence"])
        self.assertEqual(consistent["initial_unit_cost"], stale["initial_unit_cost"])
        self.assertEqual((consistent["initial_demand"], stale["initial_demand"]), (1, 2))
        self.assertEqual(initial_packet(consistent)["observation"], initial_packet(stale)["observation"])
        # Returned trial objects do not share mutable beliefs or memory lists.
        stale["initial_evidence"][0]["measurement"]["unit_cost"] = 11
        self.assertEqual(consistent["initial_evidence"][0]["measurement"]["unit_cost"], 3)

    def test_prior_measurements_are_reproducible_executed_receipts(self):
        trial = trials_by_id()["belief_stale"]
        world = ReflectiveWorld(trial["case"])
        for index, (action, imported) in enumerate(zip(("reference", "inspect", "work"), trial["initial_evidence"])):
            actual = world.step(action)
            self.assertEqual(imported["t"], index - 3)
            self.assertEqual(imported["origin"]["original_t"], actual["t"])
            for key, value in actual.items():
                if key != "t":
                    self.assertEqual(imported[key], value)
        self.assertEqual(len({x["evidence_id"] for x in trial["initial_evidence"]}), 3)


class BaselineProtocolTests(unittest.TestCase):
    def test_decisions_use_public_packets_without_world_access_or_mutation(self):
        packet = initial_packet(trials_by_id()["nominal"])
        original = deepcopy(packet)
        # Policy calls must not instantiate or inspect an actual-world object.
        with mock.patch("anticipatory_agents.reflective_experiments.ReflectiveWorld",
                        side_effect=AssertionError("baseline attempted private-world access")):
            for mode in ("conservative", "diagnostic"):
                decision = baseline_decision(packet, mode)
                self.assertEqual(decision["packet_id"], packet["packet_id"])
                self.assertEqual(decision["model_refs"], packet["model_refs"])
                self.assertIn("Scripted", decision["rationale"])
                self.assertEqual(set(decision["self_assessment"]["held_models"]),
                                 set(packet["model_refs"].values()))
        self.assertEqual(packet, original)

    def test_ambiguous_actual_worlds_produce_identical_public_episodes(self):
        trials = trials_by_id()
        for mode in ("conservative", "diagnostic"):
            a = run_trial(trials["ambiguous_self"], mode, "paired-agent")
            b = run_trial(trials["ambiguous_environment"], mode, "paired-agent")
            self.assertEqual(public_episode(a), public_episode(b))
            self.assertEqual(a["registry"]["self_version"], 1)
            self.assertEqual(a["registry"]["environment_version"], 1)
            if mode == "diagnostic":
                self.assertTrue(any(h["locus"] == "undetermined"
                                    for event in a["events"] for h in event["decision"]["hypotheses"]))

    def test_diagnostic_calibrates_changed_factors_without_new_equation(self):
        trials = trials_by_id()
        for name, expected_unit, expected_demand in (
            ("self_changed", 5, 1), ("environment_changed", 3, 2), ("both_changed", 4, 1.5),
        ):
            with self.subTest(name=name):
                result = run_trial(trials[name], "diagnostic", "calibration-agent")
                self.assertEqual(result["registry"]["self_parameters"]["unit_cost"], expected_unit)
                self.assertEqual(result["registry"]["environment_parameters"]["demand"], expected_demand)
                self.assertEqual(result["registry"]["work_cost_expression"], "unit_cost * demand")
                revisions = [e for e in result["events"] if e["revision_event"]]
                self.assertEqual(len(revisions), 1)
                self.assertEqual(revisions[0]["revision_event"]["status"], "adopted")
                self.assertEqual(revisions[0]["receipt"]["energy_before"] -
                                 revisions[0]["receipt"]["energy_after"], 1)

    def test_stale_belief_can_be_corrected_from_existing_measured_memory(self):
        trials = trials_by_id()
        stale = initial_packet(trials["belief_stale"])
        consistent = initial_packet(trials["belief_consistent"])
        revision = baseline_decision(stale, "diagnostic")
        self.assertEqual(revision["action"], "revise")
        self.assertEqual(revision["revision"]["environment_parameters"], {"demand": 1})
        self.assertEqual(revision["revision"]["evidence_ids"], ["prior-episode-001"])
        self.assertIn(baseline_decision(consistent, "diagnostic")["action"], ("work", "charge", "idle"))
        corrected = run_trial(trials["belief_stale"], "diagnostic", "corrected-agent")
        frozen = run_trial(trials["belief_stale"], "conservative", "frozen-agent")
        self.assertEqual(corrected["registry"]["environment_parameters"]["demand"], 1)
        self.assertEqual(frozen["registry"]["environment_parameters"]["demand"], 2)
        self.assertEqual(sum(e["decision"]["action"] == "revise" for e in corrected["events"]), 1)

    def test_invalid_mode_and_terminated_packet_are_rejected(self):
        packet = initial_packet(trials_by_id()["nominal"])
        with self.assertRaises(ValueError):
            baseline_decision(packet, "pretend_llm")
        with self.assertRaises(ValueError):
            baseline_decision({"done": True}, "diagnostic")

    def test_all_comparisons_complete_and_are_explicitly_scripted(self):
        outcomes = run_baselines()
        self.assertEqual(len(outcomes), 22)
        for result in outcomes:
            self.assertEqual(set(result), {"trial_id", "mode", "public_episode", "evaluation"})
            self.assertTrue(result["evaluation"]["done"])
            self.assertTrue(result["public_episode"]["summary"]["finished"])
            self.assertTrue(all(e["source"]["kind"] == "scripted_baseline"
                                for e in result["public_episode"]["events"]))


if __name__ == "__main__":
    unittest.main()
