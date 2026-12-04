"""Integration contracts for protocol fidelity, causal timing, and reporting."""

import json
import unittest
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

from anticipatory_agents.cost_model import PublicReceipt
from anticipatory_agents.experiment import run_episode as run_legacy_episode
from anticipatory_agents.experiment_v2 import (
    POLICY_NAMES,
    FixedObserver,
    matched_observations,
    model_intervention,
    public_receipt,
    run_episode,
    v2_policies,
)
from anticipatory_agents.policies import AnticipatoryPolicy, ReactivePolicy
from anticipatory_agents.scenarios import battery
from anticipatory_agents.v2_cases import learning_battery, observation_sequences
from anticipatory_agents.world import Action, ModelSpec, Observation, Scenario, StepResult


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_RECEIPT_FIELDS = {
    "t", "action", "energy_before", "energy_after", "completed_work", "brownout",
}


def physical_payload(scenario):
    return (
        scenario.initial_energy,
        scenario.actual_supply,
        scenario.forecast_supply,
        scenario.actual_work_cost,
        scenario.model,
    )


@dataclass
class MutableDecision:
    """Let feedback visibly corrupt the live object after it should be logged."""

    action: Action
    rationale: str
    predicted_energy_after: int
    predicted_brownout: bool
    score: tuple | None = None
    plan: tuple = ()
    model_states: int = 0


class ReceiptBoundarySpy:
    """A fixed action script that learns only from successful public receipts."""

    name = "receipt_boundary_spy"

    def __init__(self, test):
        self.test = test
        self.model = ModelSpec()
        self.estimate = 3
        self.updates = 0
        self.calls = []
        self.decisions = []

    def snapshot(self):
        return {
            "estimate": self.estimate,
            "updates": self.updates,
            "pending_value": None,
            "pending_count": 0,
            "supported": True,
        }

    def decide(self, observation):
        self.test.assertIs(type(observation), Observation)
        self.test.assertEqual(
            set(asdict(observation)),
            {"t", "horizon", "energy", "current_supply", "forecast_supply"},
        )
        self.test.assertFalse(hasattr(observation, "actual_work_cost"))
        self.test.assertFalse(hasattr(observation, "actual_supply"))
        self.calls.append(("decide", observation.t, self.estimate))
        action = (Action.WORK, Action.CHARGE, Action.WORK)[observation.t]
        energy = observation.energy
        if action is Action.CHARGE:
            energy = min(12, energy + 5 * observation.current_supply)
        energy -= 1 + (self.estimate if action is Action.WORK else 0)
        decision = MutableDecision(
            action, "Prediction made before feedback.", max(0, energy), energy < 0,
        )
        self.decisions.append(decision)
        return decision

    def observe(self, receipt):
        self.test.assertIs(type(receipt), PublicReceipt)
        self.test.assertEqual(set(asdict(receipt)), PUBLIC_RECEIPT_FIELDS)
        self.calls.append(("observe", receipt.t, self.estimate))
        previous = self.estimate
        observed = None
        status = "ignored"
        if receipt.action is Action.WORK and receipt.completed_work and not receipt.brownout:
            observed = receipt.energy_before - receipt.energy_after - 1
            if observed != self.estimate:
                self.estimate = observed
                self.updates += 1
                status = "updated"
            else:
                status = "stable"
        # A runner that serializes after observe() would record this hindsight value.
        self.decisions[-1].predicted_energy_after = 999
        self.decisions[-1].rationale = "Mutated after feedback."
        return {
            "t": receipt.t,
            "status": status,
            "previous_estimate": previous,
            "estimate": self.estimate,
            "observed_cost": observed,
            "pending_value": None,
            "pending_count": 0,
            "revision": self.updates,
        }


class ProtocolFidelityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((ROOT / "experiment_plan_v02.json").read_text(encoding="utf-8"))

    def test_all_48_case_payloads_match_the_frozen_manifest(self):
        cases = learning_battery()
        declared = self.plan["learning_battery"]
        self.assertIsInstance(cases, tuple)
        self.assertEqual((len(cases), declared["case_count"]), (48, 48))
        self.assertEqual(len({case.name for case in cases}), 48)
        self.assertEqual(len({physical_payload(case) for case in cases}), 48)
        self.assertEqual(len(declared["cases"]), 48)
        for case, planned in zip(cases, declared["cases"]):
            with self.subTest(case=case.name):
                self.assertEqual(case.name, planned["name"])
                self.assertEqual(case.family, planned["family"])
                self.assertEqual(case.initial_energy, planned["initial_energy"])
                self.assertEqual(case.horizon, 24)
                self.assertEqual(asdict(case.model), self.plan["nominal_model"])
                for attribute in ("actual_supply", "forecast_supply", "actual_work_cost"):
                    self.assertEqual(getattr(case, attribute), tuple(planned[attribute]))
                self.assertEqual(case.actual_supply, case.forecast_supply)
                self.assertEqual(
                    case.name,
                    f"{case.family}_e{case.initial_energy}_s{planned['naming_shift']}",
                )

    def test_observation_fixtures_match_manifest_and_fixed_samples(self):
        expected = {
            "stable": (3, 3, 3, 3, 3, 3),
            "persistent_rise": (3, 3, 5, 5, 5, 5),
            "persistent_fall": (3, 3, 1, 1, 1, 1),
            "single_pulse": (3, 3, 5, 3, 3, 3),
            "double_pulse": (3, 3, 5, 5, 3, 3),
            "alternating": (3, 5, 3, 5, 3, 5),
        }
        declared = self.plan["comparisons"]["identical_observations"]["sequences"]
        self.assertEqual(observation_sequences(), expected)
        self.assertEqual({name: tuple(values) for name, values in declared.items()}, expected)
        self.assertEqual(tuple(self.plan["policies"]), POLICY_NAMES)

    def test_four_primary_payloads_are_previously_seen_legacy_cases(self):
        legacy = {physical_payload(case): case.name for case in battery()}
        overlap = {
            (case.name, legacy[physical_payload(case)])
            for case in learning_battery()
            if physical_payload(case) in legacy
        }
        self.assertEqual(
            overlap,
            {
                ("nominal_e8_s0", "steady_e8"),
                ("nominal_e10_s0", "steady_e10"),
                ("persistent_rise_e8_s6", "cost_shift_e8_s6"),
                ("persistent_rise_e10_s6", "cost_shift_e10_s6"),
            },
        )


class ReceiptAndMetricTests(unittest.TestCase):
    def test_projection_exposes_exactly_six_public_fields(self):
        result = StepResult(
            t=2, action=Action.WORK, energy_before=8, energy_after=2,
            supply=1, work_cost=5, tasks=1, brownout=False, done=False,
        )
        receipt = public_receipt(result)
        self.assertIs(type(receipt), PublicReceipt)
        self.assertEqual({field.name for field in fields(receipt)}, PUBLIC_RECEIPT_FIELDS)
        self.assertEqual(
            asdict(receipt),
            {"t": 2, "action": Action.WORK, "energy_before": 8, "energy_after": 2,
             "completed_work": True, "brownout": False},
        )
        # Hidden evaluator metadata cannot affect the public projection.
        self.assertEqual(
            receipt,
            public_receipt(replace(result, supply=0, work_cost=99, done=True)),
        )
        for hidden in ("supply", "work_cost", "actual_work_cost", "done"):
            self.assertFalse(hasattr(receipt, hidden))

    def test_runner_freezes_predictions_before_feedback_and_scores_prior_estimates(self):
        scenario = Scenario("spy_cost5", "test", 10, (1, 1, 1), (1, 1, 1), (5, 5, 5))
        spy = ReceiptBoundarySpy(self)
        episode = run_episode(scenario, spy)
        trace = episode["trace"]
        summary = episode["summary"]

        self.assertEqual(
            spy.calls,
            [("decide", 0, 3), ("observe", 0, 3),
             ("decide", 1, 5), ("observe", 1, 5),
             ("decide", 2, 5), ("observe", 2, 5)],
        )
        self.assertEqual([d.predicted_energy_after for d in spy.decisions], [999, 999, 999])
        self.assertEqual([r["decision"]["predicted_energy_after"] for r in trace], [6, 8, 2])
        self.assertEqual([r["outcome"]["energy_after"] for r in trace], [4, 8, 2])
        self.assertEqual([r["model_before"]["estimate"] for r in trace], [3, 5, 5])
        self.assertEqual([r["model_after"]["estimate"] for r in trace], [5, 5, 5])
        self.assertTrue(all(r["decision"]["rationale"] == "Prediction made before feedback."
                            for r in trace))
        self.assertEqual((summary["survived"], summary["tasks"], summary["final_energy"]),
                         (True, 2, 2))
        self.assertAlmostEqual(summary["one_step_energy_mae"], 2 / 3)
        self.assertEqual(summary["work_cost_prediction_error_sum"], 2)
        self.assertEqual(summary["work_cost_prediction_mae"], 1)
        self.assertEqual((summary["work_attempts"], summary["valid_work_observations"],
                          summary["censored_work_observations"]), (2, 2, 0))
        self.assertEqual((summary["changed_cost_work_attempts"],
                          summary["changed_cost_valid_observations"]), (2, 2))
        self.assertEqual((summary["revisions"], summary["final_work_cost_estimate"]), (1, 5))
        segment = episode["cost_segments"][0]
        self.assertEqual((segment["adoption_t"], segment["work_observations_through_adoption"]),
                         (0, 1))

    def test_censored_failure_is_excluded_from_exact_work_cost_error(self):
        scenario = Scenario("censored", "test", 4, (1, 1), (1, 1), (5, 5))
        episode = run_episode(scenario, FixedObserver(ReactivePolicy(scenario.model)))
        summary = episode["summary"]
        self.assertFalse(summary["survived"])
        self.assertEqual((summary["attempted_steps"], summary["successful_steps"]), (1, 0))
        self.assertEqual((summary["work_attempts"], summary["valid_work_observations"],
                          summary["censored_work_observations"]), (1, 0, 1))
        self.assertEqual(summary["work_cost_prediction_error_sum"], 0)
        self.assertIsNone(summary["work_cost_prediction_mae"])
        self.assertEqual(summary["changed_cost_valid_observations"], 0)
        self.assertIsNone(episode["cost_segments"][0]["first_observation_t"])


class MatchedObservationTests(unittest.TestCase):
    def test_prospective_errors_revisions_and_final_estimates_match_fixed_oracles(self):
        # Each tuple is (pre-update predictions, total absolute error, revisions, final estimate).
        expected = {
            ("stable", "frozen"): ((3, 3, 3, 3, 3, 3), 0, 0, 3),
            ("stable", "immediate"): ((3, 3, 3, 3, 3, 3), 0, 0, 3),
            ("stable", "confirmed"): ((3, 3, 3, 3, 3, 3), 0, 0, 3),
            ("persistent_rise", "frozen"): ((3, 3, 3, 3, 3, 3), 8, 0, 3),
            ("persistent_rise", "immediate"): ((3, 3, 3, 5, 5, 5), 2, 1, 5),
            ("persistent_rise", "confirmed"): ((3, 3, 3, 3, 5, 5), 4, 1, 5),
            ("persistent_fall", "frozen"): ((3, 3, 3, 3, 3, 3), 8, 0, 3),
            ("persistent_fall", "immediate"): ((3, 3, 3, 1, 1, 1), 2, 1, 1),
            ("persistent_fall", "confirmed"): ((3, 3, 3, 3, 1, 1), 4, 1, 1),
            ("single_pulse", "frozen"): ((3, 3, 3, 3, 3, 3), 2, 0, 3),
            ("single_pulse", "immediate"): ((3, 3, 3, 5, 3, 3), 4, 2, 3),
            ("single_pulse", "confirmed"): ((3, 3, 3, 3, 3, 3), 2, 0, 3),
            ("double_pulse", "frozen"): ((3, 3, 3, 3, 3, 3), 4, 0, 3),
            ("double_pulse", "immediate"): ((3, 3, 3, 5, 5, 3), 4, 2, 3),
            ("double_pulse", "confirmed"): ((3, 3, 3, 3, 5, 5), 8, 2, 3),
            ("alternating", "frozen"): ((3, 3, 3, 3, 3, 3), 6, 0, 3),
            ("alternating", "immediate"): ((3, 3, 5, 3, 5, 3), 10, 5, 5),
            ("alternating", "confirmed"): ((3, 3, 3, 3, 3, 3), 6, 0, 3),
        }
        records = matched_observations()["records"]
        self.assertEqual(len(records), 18)
        self.assertEqual({(r["fixture"], r["estimator"]) for r in records}, set(expected))
        fixtures = observation_sequences()
        for record in records:
            key = (record["fixture"], record["estimator"])
            with self.subTest(fixture=key[0], estimator=key[1]):
                predictions, error_sum, revisions, final_estimate = expected[key]
                self.assertEqual(record["samples"], 6)
                self.assertEqual(
                    tuple(r["prediction_before_sample"] for r in record["trace"]),
                    predictions,
                )
                self.assertEqual(sum(r["absolute_error"] for r in record["trace"]), error_sum)
                self.assertAlmostEqual(record["prospective_mae"], error_sum / 6)
                self.assertEqual((record["revisions"], record["final_estimate"]),
                                 (revisions, final_estimate))
                for sample, (row, cost) in enumerate(zip(record["trace"], fixtures[key[0]])):
                    self.assertEqual(row["sample"], sample)
                    self.assertEqual(row["observed_cost"], cost)
                    self.assertEqual(
                        row["receipt"],
                        {"t": sample, "action": Action.WORK, "energy_before": 11,
                         "energy_after": 10 - cost, "completed_work": True, "brownout": False},
                    )


class CausalAndIsolationTests(unittest.TestCase):
    def test_common_history_intervention_changes_action_with_only_model_different(self):
        intervention = model_intervention()
        frozen, learned = intervention["episodes"]
        prefix = ["work", "charge", "work", "charge", "charge", "idle", "idle", "idle"]
        self.assertEqual(intervention["forced_prefix"], prefix)
        self.assertEqual(
            [r["receipt"] for r in frozen["trace"][:8]],
            [r["receipt"] for r in learned["trace"][:8]],
        )
        self.assertEqual(
            [r["receipt"]["energy_after"] for r in frozen["trace"][:8]],
            [5, 9, 3, 7, 11, 10, 9, 8],
        )
        self.assertEqual(
            [r["observation"] for r in frozen["trace"][:9]],
            [r["observation"] for r in learned["trace"][:9]],
        )
        expected_observation = {
            "t": 8, "horizon": 17, "energy": 8, "current_supply": 1,
            "forecast_supply": (1, 1, 0, 0, 0, 0, 0, 0, 0),
        }
        for episode in (frozen, learned):
            self.assertTrue(all(r["forced_action"] for r in episode["trace"][:8]))
            self.assertFalse(any(r["forced_action"] for r in episode["trace"][8:]))
            self.assertEqual(episode["trace"][8]["observation"], expected_observation)
        self.assertEqual(
            [(r["estimate"], r["decision"]["action"]) for r in intervention["comparison"]],
            [(3, "work"), (5, "charge")],
        )
        self.assertEqual(
            [(e["summary"]["survived"], e["summary"]["successful_steps"],
              e["summary"]["tasks"], e["summary"]["final_energy"])
             for e in (frozen, learned)],
            [(False, 16, 3, 0), (True, 17, 2, 4)],
        )

    def test_factory_creates_separate_estimator_state_for_every_policy_and_case(self):
        first = {p.name: p for p in v2_policies(ModelSpec())}
        self.assertEqual(tuple(first), POLICY_NAMES)
        receipt = PublicReceipt(0, Action.WORK, 11, 5, True, False)
        observation = Observation(0, 3, 11, 1, (1, 1, 1))
        first["instant_reserve"].record_action(observation, Action.WORK)
        first["instant_reserve"].observe(receipt)
        first["confirmed_reserve"].record_action(observation, Action.WORK)
        first["confirmed_reserve"].observe(receipt)
        self.assertEqual(first["instant_reserve"].snapshot()["estimate"], 5)
        self.assertEqual(first["confirmed_reserve"].snapshot()["pending_count"], 1)
        self.assertEqual(first["confirmed_no_reserve"].snapshot()["pending_count"], 0)

        second = {p.name: p for p in v2_policies(ModelSpec())}
        for name in POLICY_NAMES:
            with self.subTest(policy=name):
                self.assertIsNot(first[name], second[name])
                self.assertEqual(second[name].snapshot()["estimate"], 3)
                self.assertEqual(second[name].snapshot()["updates"], 0)
                self.assertEqual(second[name].snapshot()["pending_count"], 0)
        confirmed = first["confirmed_reserve"]
        confirmed.record_action(Observation(1, 3, 5, 1, (1, 1)), Action.CHARGE)
        confirmed.observe(PublicReceipt(1, Action.CHARGE, 5, 9, False, False))
        confirmed.record_action(Observation(2, 3, 9, 1, (1,)), Action.WORK)
        confirmed.observe(PublicReceipt(2, Action.WORK, 9, 3, True, False))
        self.assertEqual(first["confirmed_reserve"].snapshot()["estimate"], 5)
        self.assertEqual(second["confirmed_reserve"].snapshot()["estimate"], 3)

    def test_exact_nominal_models_have_zero_prediction_error(self):
        scenario = Scenario("nominal_unit", "test", 8, (1,) * 8, (1,) * 8, (3,) * 8)
        for policy in v2_policies(scenario.model):
            with self.subTest(policy=policy.name):
                summary = run_episode(scenario, policy)["summary"]
                self.assertTrue(summary["survived"])
                self.assertGreater(summary["valid_work_observations"], 0)
                self.assertEqual(summary["one_step_energy_mae"], 0)
                self.assertEqual(summary["work_cost_prediction_error_sum"], 0)
                self.assertEqual(summary["work_cost_prediction_mae"], 0)
                self.assertEqual((summary["revisions"], summary["final_work_cost_estimate"]),
                                 (0, 3))


class LegacyCompatibilityTests(unittest.TestCase):
    def test_fixed_observer_preserves_all_three_original_baselines_on_all_27_cases(self):
        for scenario in battery():
            baselines = (
                ReactivePolicy(scenario.model, 4, "reactive"),
                ReactivePolicy(scenario.model, 8, "reactive_conservative"),
                AnticipatoryPolicy(scenario.model, True, "anticipatory_forecast"),
            )
            for baseline in baselines:
                with self.subTest(scenario=scenario.name, policy=baseline.name):
                    legacy = run_legacy_episode(scenario, baseline)
                    current = run_episode(scenario, FixedObserver(baseline), suite="legacy")
                    self.assertEqual(
                        {key: current["summary"][key] for key in legacy["summary"]},
                        legacy["summary"],
                    )
                    self.assertEqual(
                        [
                            {key: row[key] for key in ("observation", "decision", "outcome")}
                            for row in current["trace"]
                        ],
                        legacy["trace"],
                    )


if __name__ == "__main__":
    unittest.main()

