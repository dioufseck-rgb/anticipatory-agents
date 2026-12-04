"""Constrained search, prospective learning, and public receipt provenance."""

import itertools
import unittest
from dataclasses import replace

from anticipatory_agents.adaptive import AdaptiveDecision, AdaptivePolicy
from anticipatory_agents.cost_model import PublicReceipt
from anticipatory_agents.policies import AnticipatoryPolicy, Decision
from anticipatory_agents.world import Action, Environment, ModelSpec, Observation, Scenario, transition


def public_receipt(result):
    return PublicReceipt(
        t=result.t,
        action=result.action,
        energy_before=result.energy_before,
        energy_after=result.energy_after,
        completed_work=bool(result.tasks),
        brownout=result.brownout,
    )


def exhaustive_plan(model, energy, supply, reserve_energy):
    """Enumerate action strings independently of the memoized planner."""

    best_score = None
    best_prefix = None
    for actions in itertools.product(Action, repeat=len(supply)):
        current, tasks, steps, failed, admissible = energy, 0, 0, False, True
        prefix = []
        for action, available in zip(actions, supply):
            if action is Action.WORK and current < reserve_energy:
                admissible = False
                break
            prefix.append(action)
            outcome = transition(current, action, available, model.work_cost, model)
            current = outcome.energy
            if outcome.brownout:
                failed = True
                break
            steps += 1
            tasks += outcome.tasks
        if not admissible:
            continue
        score = (int(not failed), steps, tasks, current)
        if best_score is None or score > best_score:
            best_score, best_prefix = score, tuple(prefix)
    return best_score, best_prefix


class ConstrainedPlannerTests(unittest.TestCase):
    def test_search_matches_exhaustive_scores_plans_and_ties(self):
        for model, energies, reserve_upper in (
            (ModelSpec(), (0, 7, 8, 12), 7),
            (ModelSpec(capacity=6, work_cost=2, charge_rate=3), (0, 3, 4, 6), 3),
            (ModelSpec(), (0, 4, 8, 12), None),
        ):
            for energy in energies:
                for supply in ((1, 1, 1, 1), (1, 0, 0, 1), (0, 0, 0, 0)):
                    with self.subTest(model=model, energy=energy, supply=supply, gate=reserve_upper):
                        policy = AdaptivePolicy(model, "enumeration", reserve_upper=reserve_upper)
                        decision = policy.decide(Observation(0, 4, energy, supply[0], supply))
                        score, actions = exhaustive_plan(model, energy, supply, policy.reserve_energy)
                        self.assertEqual(decision.score, score)
                        self.assertEqual(tuple(Action(step.action) for step in decision.plan), actions)
                        self.assertEqual(decision.action, actions[0])
                        current = energy
                        for step in decision.plan:
                            if step.action == Action.WORK.value:
                                self.assertGreaterEqual(current, policy.reserve_energy)
                            current = step.energy_after
                        self.assertIsInstance(decision, Decision)
                        self.assertIsInstance(decision, AdaptiveDecision)

    def test_gate_boundary_and_pruning_accounting(self):
        below = AdaptivePolicy(ModelSpec(), "below").decide(Observation(0, 1, 7, 1, (1,)))
        at = AdaptivePolicy(ModelSpec(), "at").decide(Observation(0, 1, 8, 1, (1,)))
        self.assertEqual(below.action, Action.CHARGE)
        self.assertEqual(at.action, Action.WORK)
        self.assertEqual((below.reserve_energy, at.reserve_energy), (8, 8))
        self.assertEqual((below.work_actions_pruned, at.work_actions_pruned), (1, 0))

    def test_without_gate_initial_planner_matches_original(self):
        model = ModelSpec()
        observation = Observation(0, 9, 8, 1, (1, 1, 0, 0, 0, 0, 0, 0, 0))
        original = AnticipatoryPolicy(model).decide(observation)
        adaptive = AdaptivePolicy(model, "no-reserve", reserve_upper=None).decide(observation)
        self.assertEqual((adaptive.score, adaptive.plan), (original.score, original.plan))
        self.assertEqual((adaptive.reserve_energy, adaptive.work_actions_pruned), (0, 0))

    def test_forced_action_is_labeled_and_exempt_from_the_gate(self):
        policy = AdaptivePolicy(ModelSpec(), "forced")
        decision = policy.record_action(Observation(0, 2, 4, 1, (1, 1)), Action.WORK)
        self.assertEqual(decision.action, Action.WORK)
        self.assertEqual(decision.predicted_energy_after, 0)
        self.assertIn("Forced action intervention", decision.rationale)
        self.assertEqual((decision.plan, decision.score, decision.model_states), ((), None, 0))
        self.assertEqual((decision.reserve_energy, decision.work_actions_pruned), (8, 0))
        policy.observe(PublicReceipt(0, Action.WORK, 4, 0, True, False))


class LearnedModelInterventionTests(unittest.TestCase):
    def test_common_prefix_changes_only_the_estimate_then_the_present_action(self):
        model = ModelSpec()
        supply = (1,) * 10 + (0,) * 7
        scenario = Scenario("causal-prefix", "test", 11, supply, supply, (5,) * 17, model)
        environment = Environment(scenario)
        frozen = AdaptivePolicy(model, "frozen", learn=False)
        learned = AdaptivePolicy(model, "learned")
        prefix = (
            Action.WORK, Action.CHARGE, Action.WORK, Action.CHARGE,
            Action.CHARGE, Action.IDLE, Action.IDLE, Action.IDLE,
        )
        observed_energies = []
        for action in prefix:
            observation = environment.observe()
            frozen_before = frozen.record_action(observation, action)
            learned_before = learned.record_action(observation, action)
            if observation.t < 3:
                self.assertEqual(learned_before.model_snapshot["estimate"], 3)
            result = environment.step(action)
            receipt = public_receipt(result)
            frozen.observe(receipt)
            learned.observe(receipt)
            observed_energies.append(result.energy_after)
            if observation.t == 0:
                self.assertEqual((learned.snapshot()["estimate"], learned.snapshot()["pending_value"]), (3, 5))
                self.assertEqual(learned_before.predicted_energy_after, 7)
                self.assertEqual(frozen_before.predicted_energy_after, 7)

        self.assertEqual(observed_energies, [5, 9, 3, 7, 11, 10, 9, 8])
        observation = environment.observe()
        self.assertEqual((observation.t, observation.energy, observation.horizon), (8, 8, 17))
        frozen_decision = frozen.decide(observation)
        learned_decision = learned.decide(observation)
        self.assertEqual(frozen_decision.action, Action.WORK)
        self.assertEqual(learned_decision.action, Action.CHARGE)
        self.assertEqual((frozen_decision.reserve_energy, learned_decision.reserve_energy), (8, 8))
        self.assertEqual((frozen_decision.model_snapshot["estimate"], learned_decision.model_snapshot["estimate"]), (3, 5))
        self.assertEqual((frozen.snapshot()["updates"], learned.snapshot()["updates"]), (0, 1))
        self.assertEqual(model.work_cost, 3)
        self.assertEqual(learned.model.work_cost, 3)

    def test_frozen_receipts_never_change_valid_model_snapshot(self):
        policy = AdaptivePolicy(ModelSpec(), "frozen", learn=False, confirmations=1)
        initial = policy.snapshot()
        decision = policy.record_action(Observation(0, 2, 8, 1, (1, 1)), Action.WORK)
        event = policy.observe(PublicReceipt(0, Action.WORK, 8, 2, True, False))
        self.assertEqual((event["status"], event["observed_cost"], event["estimate"]), ("frozen", 5, 3))
        self.assertEqual((event["revision"], event["pending_count"]), (0, 0))
        self.assertEqual(policy.snapshot(), initial)
        self.assertEqual(decision.model_snapshot, initial)

    def test_episode_state_and_prospective_snapshots_are_detached(self):
        model = ModelSpec()
        first = AdaptivePolicy(model, "first", confirmations=1)
        second = AdaptivePolicy(model, "second", confirmations=1)
        decision = first.record_action(Observation(0, 2, 8, 1, (1, 1)), Action.WORK)
        first.observe(PublicReceipt(0, Action.WORK, 8, 2, True, False))
        self.assertEqual((first.estimator.estimate, second.estimator.estimate), (5, 3))
        self.assertEqual(decision.model_snapshot["estimate"], 3)
        detached = first.snapshot()
        detached["estimate"] = 99
        decision.model_snapshot["estimate"] = 99
        self.assertEqual(first.snapshot()["estimate"], 5)
        self.assertEqual(second.snapshot()["observations"], 0)


class ReceiptBindingTests(unittest.TestCase):
    def test_mismatch_does_not_consume_action_or_update_model_and_duplicate_is_rejected(self):
        policy = AdaptivePolicy(ModelSpec(), "binding", confirmations=1)
        observation = Observation(0, 3, 8, 1, (1, 1, 1))
        policy.record_action(observation, Action.WORK)
        valid = PublicReceipt(0, Action.WORK, 8, 2, True, False)
        initial = policy.snapshot()
        mismatches = (
            None,
            {"t": 0},
            replace(valid, t=1),
            replace(valid, t=False),
            replace(valid, t=0.0),
            replace(valid, action=Action.CHARGE),
            replace(valid, action="work"),
            replace(valid, energy_before=7),
            replace(valid, energy_before=8.0),
        )
        for receipt in mismatches:
            with self.subTest(receipt=receipt), self.assertRaises(ValueError):
                policy.observe(receipt)
            self.assertEqual(policy.snapshot(), initial)
        with self.assertRaises(ValueError):
            policy.decide(observation)
        with self.assertRaises(ValueError):
            policy.record_action(observation, Action.CHARGE)
        self.assertEqual(policy.observe(valid)["status"], "updated")
        self.assertEqual(policy.estimator.estimate, 5)
        with self.assertRaises(ValueError):
            policy.observe(valid)

    def test_observation_times_are_sequential_and_horizon_is_fixed(self):
        policy = AdaptivePolicy(ModelSpec(), "sequence")
        with self.assertRaises(ValueError):
            policy.decide(Observation(1, 3, 8, 1, (1, 1)))
        with self.assertRaises(ValueError):
            policy.observe(PublicReceipt(0, Action.WORK, 8, 4, True, False))
        policy.record_action(Observation(0, 3, 8, 1, (1, 1, 1)), Action.IDLE)
        policy.observe(PublicReceipt(0, Action.IDLE, 8, 7, False, False))
        for observation in (
            Observation(0, 3, 7, 1, (1, 1, 1)),
            Observation(2, 3, 7, 1, (1,)),
            Observation(1, 4, 7, 1, (1, 1, 1)),
        ):
            with self.subTest(observation=observation), self.assertRaises(ValueError):
                policy.decide(observation)
        policy.decide(Observation(1, 3, 7, 1, (1, 1)))

    def test_same_bound_malformed_outputs_disable_all_future_planned_work(self):
        valid = PublicReceipt(0, Action.WORK, 12, 6, True, False)
        for learn in (True, False):
            for invalid in (
                replace(valid, energy_after=True),
                replace(valid, energy_after=-1),
                replace(valid, energy_after=5.5),
                replace(valid, completed_work=1),
                replace(valid, brownout=0),
                replace(valid, energy_after=3),  # Exact extra cost 8 violates supplied bounds.
            ):
                with self.subTest(learn=learn, invalid=invalid):
                    policy = AdaptivePolicy(ModelSpec(), "unsupported", learn=learn)
                    policy.record_action(Observation(0, 4, 12, 1, (1, 1, 1, 1)), Action.WORK)
                    event = policy.observe(invalid)
                    self.assertEqual(event["status"], "unsupported")
                    self.assertFalse(policy.estimator.supported)
                    self.assertEqual((policy.estimator.estimate, policy.snapshot()["updates"]), (3, 0))
                    decision = policy.decide(Observation(1, 4, 8, 1, (1, 1, 1)))
                    self.assertFalse(decision.work_enabled)
                    self.assertTrue(all(step.action != "work" for step in decision.plan))
                    self.assertGreater(decision.work_actions_pruned, 0)

    def test_zero_success_is_exact_brownout_is_censored_and_terminal(self):
        successful = AdaptivePolicy(ModelSpec(), "zero", confirmations=1, reserve_upper=None)
        successful.record_action(Observation(0, 2, 6, 1, (1, 1)), Action.WORK)
        event = successful.observe(PublicReceipt(0, Action.WORK, 6, 0, True, False))
        self.assertEqual((event["status"], event["observed_cost"]), ("updated", 5))
        successful.decide(Observation(1, 2, 0, 1, (1,)))

        failed = AdaptivePolicy(ModelSpec(), "failed", confirmations=1, reserve_upper=None)
        failed.record_action(Observation(0, 2, 4, 1, (1, 1)), Action.WORK)
        event = failed.observe(PublicReceipt(0, Action.WORK, 4, 0, False, True))
        self.assertEqual((event["status"], event["observed_cost"]), ("censored", None))
        self.assertEqual(failed.estimator.estimate, 3)
        with self.assertRaises(ValueError):
            failed.decide(Observation(1, 2, 0, 1, (1,)))


if __name__ == "__main__":
    unittest.main()
