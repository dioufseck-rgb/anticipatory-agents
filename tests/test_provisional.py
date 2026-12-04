"""Acceptance, precaution, and prospective prediction are separate mechanisms."""

import itertools
import unittest
from dataclasses import replace

from anticipatory_agents.adaptive import AdaptivePolicy
from anticipatory_agents.cost_model import PublicReceipt
from anticipatory_agents.provisional import ProvisionalDecision, ProvisionalPolicy
from anticipatory_agents.world import Action, Environment, ModelSpec, Observation, Scenario, transition


def receipt(result):
    return PublicReceipt(result.t, result.action, result.energy_before, result.energy_after,
                         bool(result.tasks), result.brownout)


def forced_step(environment, policies, action):
    observation = environment.observe()
    decisions = [policy.record_action(observation, action) for policy in policies]
    result = environment.step(action)
    events = [policy.observe(receipt(result)) for policy in policies]
    return decisions, result, events


def exhaustive(model, energy, supply, reserve):
    """Independent enumeration, including terminal prefixes and stable ties."""
    best = None
    best_actions = None
    for candidate in itertools.product(Action, repeat=len(supply)):
        current, tasks, successful = energy, 0, 0
        failed, admissible = False, True
        actions = []
        for action, available in zip(candidate, supply):
            if action is Action.WORK and current < reserve:
                admissible = False
                break
            actions.append(action)
            outcome = transition(current, action, available, model.work_cost, model)
            current = outcome.energy
            if outcome.brownout:
                failed = True
                break
            tasks += outcome.tasks
            successful += 1
        if not admissible:
            continue
        score = (int(not failed), successful, tasks, current)
        if best is None or score > best:
            best, best_actions = score, tuple(actions)
    return best, best_actions


class AcceptanceAndPrecautionTests(unittest.TestCase):
    def test_same_receipts_produce_identical_accepted_learning(self):
        actions = (Action.WORK, Action.CHARGE, Action.IDLE, Action.WORK,
                   Action.CHARGE, Action.CHARGE, Action.WORK, Action.CHARGE,
                   Action.WORK, Action.CHARGE, Action.WORK, Action.CHARGE,
                   Action.WORK, Action.CHARGE, Action.IDLE)
        costs = (5, 5, 5, 5, 3, 3, 3, 3, 3, 3, 5, 3, 3, 3, 3)
        supply = (1,) * len(actions)
        environment = Environment(Scenario("identical-evidence", "test", 11, supply, supply, costs))
        confirmed = AdaptivePolicy(ModelSpec(), "confirmed")
        provisional = ProvisionalPolicy(ModelSpec())
        for action in actions:
            _, _, events = forced_step(environment, (confirmed, provisional), action)
            self.assertEqual(events[0], events[1])
            self.assertEqual(confirmed.estimator.snapshot(), provisional.estimator.snapshot())
        self.assertEqual(provisional.estimator.snapshot()["updates"], 2)
        self.assertEqual(provisional.estimator.estimate, 3)
        self.assertEqual(provisional.model.work_cost, 3)

    def test_higher_pending_cost_changes_planning_before_acceptance(self):
        policy = ProvisionalPolicy(ModelSpec())
        policy.record_action(Observation(0, 4, 10, 1, (1, 1, 1, 1)), Action.WORK)
        event = policy.observe(PublicReceipt(0, Action.WORK, 10, 4, True, False))
        self.assertEqual(event["status"], "pending")
        state = policy.snapshot()
        self.assertEqual((state["estimate"], state["pending_value"], state["pending_count"]), (3, 5, 1))
        self.assertEqual((state["planning_work_cost"], state["precaution_active"], state["updates"]), (5, True, 0))
        decision = policy.decide(Observation(1, 4, 4, 1, (1, 1, 1)))
        self.assertEqual((decision.accepted_work_cost, decision.planning_work_cost), (3, 5))
        self.assertTrue(decision.precaution_active)
        self.assertEqual(policy.estimator.snapshot()["updates"], 0)

    def test_pending_decrease_waits_for_acceptance(self):
        policy = ProvisionalPolicy(ModelSpec(work_cost=5))
        policy.record_action(Observation(0, 3, 10, 1, (1, 1, 1)), Action.WORK)
        policy.observe(PublicReceipt(0, Action.WORK, 10, 8, True, False))
        state = policy.snapshot()
        self.assertEqual((state["estimate"], state["pending_value"], state["planning_work_cost"]), (5, 1, 5))
        self.assertFalse(state["precaution_active"])
        before = policy.record_action(Observation(1, 3, 8, 1, (1, 1)), Action.WORK)
        self.assertEqual((before.predicted_energy_after, before.planning_predicted_energy_after), (2, 2))
        policy.observe(PublicReceipt(1, Action.WORK, 8, 6, True, False))
        state = policy.snapshot()
        self.assertEqual((state["estimate"], state["pending_value"], state["planning_work_cost"]), (1, None, 1))
        self.assertEqual(state["updates"], 1)

    def test_nonwork_preserves_pending_without_expiry_and_stable_work_clears_it(self):
        actions = (Action.WORK, Action.CHARGE, Action.CHARGE, Action.IDLE, Action.IDLE, Action.WORK)
        costs = (5, 3, 3, 3, 3, 3)
        supply = (1,) * 6
        environment = Environment(Scenario("pending-duration", "test", 11, supply, supply, costs))
        policy = ProvisionalPolicy(ModelSpec())
        for t, action in enumerate(actions):
            forced_step(environment, (policy,), action)
            if t < 5:
                self.assertEqual((policy.estimator.estimate, policy.planning_work_cost), (3, 5))
                self.assertEqual(policy.snapshot()["pending_count"], 1)
        self.assertEqual((policy.estimator.estimate, policy.planning_work_cost), (3, 3))
        self.assertIsNone(policy.snapshot()["pending_value"])
        self.assertEqual(policy.snapshot()["updates"], 0)

    def test_censored_work_retains_evidence_without_confirmation(self):
        policy = ProvisionalPolicy(ModelSpec(), reserve_upper=None)
        policy.record_action(Observation(0, 3, 10, 1, (1, 1, 1)), Action.WORK)
        policy.observe(PublicReceipt(0, Action.WORK, 10, 4, True, False))
        policy.record_action(Observation(1, 3, 4, 1, (1, 1)), Action.WORK)
        event = policy.observe(PublicReceipt(1, Action.WORK, 4, 0, False, True))
        self.assertEqual(event["status"], "censored")
        state = policy.snapshot()
        self.assertEqual((state["estimate"], state["planning_work_cost"], state["pending_count"]), (3, 5, 1))
        self.assertEqual((state["updates"], state["censored"]), (0, 1))
        with self.assertRaises(ValueError):
            policy.decide(Observation(2, 3, 0, 1, (1,)))


class ProspectiveDecisionTests(unittest.TestCase):
    def test_accepted_prediction_and_precautionary_plan_remain_distinct(self):
        environment = Environment(Scenario("two-predictions", "test", 10,
                                           (1, 1, 1), (1, 1, 1), (5, 5, 5)))
        policy = ProvisionalPolicy(ModelSpec())
        forced_step(environment, (policy,), Action.WORK)
        forced_step(environment, (policy,), Action.CHARGE)
        self.assertEqual(environment.energy, 8)
        decision = policy.decide(environment.observe())
        self.assertIsInstance(decision, ProvisionalDecision)
        self.assertEqual(decision.action, Action.WORK)
        self.assertEqual((decision.predicted_energy_after, decision.planning_predicted_energy_after), (4, 2))
        self.assertEqual(decision.plan[0].energy_after, 2)
        self.assertEqual((decision.predicted_brownout, decision.planning_predicted_brownout), (False, False))
        self.assertEqual((decision.accepted_work_cost, decision.planning_work_cost), (3, 5))
        self.assertEqual((decision.prediction_cost_basis, decision.plan_cost_basis),
                         ("accepted_model", "precautionary_assumption"))
        result = environment.step(decision.action)
        policy.observe(receipt(result))
        self.assertEqual(policy.estimator.estimate, 5)
        self.assertEqual(decision.model_snapshot["estimate"], 3)
        self.assertEqual(decision.model_snapshot["pending_value"], 5)
        self.assertEqual(decision.predicted_energy_after, 4)
        self.assertEqual(decision.planning_predicted_energy_after, 2)

    def test_forced_action_has_both_predictions_but_no_plan_and_obeys_receipt_binding(self):
        policy = ProvisionalPolicy(ModelSpec())
        policy.record_action(Observation(0, 3, 10, 1, (1, 1, 1)), Action.WORK)
        policy.observe(PublicReceipt(0, Action.WORK, 10, 4, True, False))
        decision = policy.record_action(Observation(1, 3, 4, 1, (1, 1)), Action.WORK)
        self.assertEqual((decision.predicted_energy_after, decision.predicted_brownout), (0, False))
        self.assertEqual((decision.planning_predicted_energy_after, decision.planning_predicted_brownout), (0, True))
        self.assertEqual((decision.plan, decision.score, decision.model_states, decision.work_actions_pruned),
                         ((), None, 0, 0))
        self.assertIn("Forced action intervention", decision.rationale)
        valid = PublicReceipt(1, Action.WORK, 4, 0, True, False)
        before = policy.snapshot()
        with self.assertRaises(ValueError):
            policy.observe(replace(valid, action=Action.IDLE))
        self.assertEqual(policy.snapshot(), before)
        with self.assertRaises(ValueError):
            policy.decide(Observation(1, 3, 4, 1, (1, 1)))
        policy.observe(valid)
        self.assertFalse(policy.snapshot()["precaution_active"])
        with self.assertRaises(ValueError):
            policy.observe(valid)

    def test_no_pending_or_lower_pending_matches_the_old_planner(self):
        for energy in (0, 7, 8, 12):
            for supply in ((1, 1, 1, 1), (1, 0, 0, 1), (0, 0, 0, 0)):
                observation = Observation(0, 4, energy, supply[0], supply)
                old = AdaptivePolicy(ModelSpec(), "old").decide(observation)
                new = ProvisionalPolicy(ModelSpec()).decide(observation)
                self.assertEqual((new.action, new.plan, new.score), (old.action, old.plan, old.score))
                self.assertEqual(new.model_states, old.model_states)
                self.assertEqual(new.work_actions_pruned, old.work_actions_pruned)
        model = ModelSpec(work_cost=5)
        old, new = AdaptivePolicy(model, "old"), ProvisionalPolicy(model)
        initial = Observation(0, 5, 10, 1, (1, 1, 0, 0, 0))
        for policy in (old, new):
            policy.record_action(initial, Action.WORK)
            policy.observe(PublicReceipt(0, Action.WORK, 10, 8, True, False))
        observation = Observation(1, 5, 8, 1, (1, 0, 0, 0))
        previous, provisional = old.decide(observation), new.decide(observation)
        self.assertEqual((provisional.action, provisional.plan, provisional.score),
                         (previous.action, previous.plan, previous.score))
        self.assertFalse(provisional.precaution_active)

    def test_pending_plan_matches_exhaustive_search_and_all_work_states_obey_gate(self):
        for reserve in (7, None):
            for cost in (5, 7):
                for supply in ((1, 1, 1, 1), (1, 0, 0, 1), (0, 0, 0, 0)):
                    with self.subTest(reserve=reserve, cost=cost, supply=supply):
                        policy = ProvisionalPolicy(ModelSpec(), reserve_upper=reserve)
                        policy.record_action(Observation(0, 6, 12, 1, (1, 1) + supply), Action.WORK)
                        after_work = 12 - 1 - cost
                        policy.observe(PublicReceipt(0, Action.WORK, 12, after_work, True, False))
                        policy.record_action(Observation(1, 6, after_work, 1, (1,) + supply), Action.CHARGE)
                        energy = min(12, after_work + 5) - 1
                        policy.observe(PublicReceipt(1, Action.CHARGE, after_work, energy, False, False))
                        observation = Observation(2, 6, energy, supply[0], supply)
                        decision = policy.decide(observation)
                        model = replace(ModelSpec(), work_cost=cost)
                        score, actions = exhaustive(model, energy, supply, policy.reserve_energy)
                        self.assertEqual(decision.score, score)
                        self.assertEqual(tuple(Action(step.action) for step in decision.plan), actions)
                        current = energy
                        for step in decision.plan:
                            if step.action == Action.WORK.value:
                                self.assertGreaterEqual(current, policy.reserve_energy)
                            current = step.energy_after

    def test_unsupported_receipt_disables_work_without_accepting_the_cost(self):
        policy = ProvisionalPolicy(ModelSpec())
        policy.record_action(Observation(0, 4, 12, 1, (1, 1, 1, 1)), Action.WORK)
        policy.observe(PublicReceipt(0, Action.WORK, 12, 3, True, False))
        state = policy.snapshot()
        self.assertFalse(state["supported"])
        self.assertFalse(state["precaution_active"])
        self.assertEqual((state["estimate"], state["planning_work_cost"], state["updates"]), (3, 3, 0))
        decision = policy.decide(Observation(1, 4, 3, 1, (1, 1, 1)))
        self.assertFalse(decision.work_enabled)
        self.assertTrue(all(step.action != Action.WORK.value for step in decision.plan))
        self.assertGreater(decision.work_actions_pruned, 0)


class PendingEvidenceInterventionTests(unittest.TestCase):
    def test_identical_accepted_and_pending_states_different_present_action(self):
        supply = (1,) * 8 + (0,) * 7
        environment = Environment(Scenario("pending-intervention", "test", 11, supply, supply, (5,) * 15))
        confirmed = AdaptivePolicy(ModelSpec(), "confirmed")
        provisional = ProvisionalPolicy(ModelSpec())
        prefix = (Action.WORK, Action.CHARGE, Action.CHARGE, Action.IDLE, Action.IDLE, Action.IDLE)
        energies = []
        for action in prefix:
            _, result, _ = forced_step(environment, (confirmed, provisional), action)
            energies.append(result.energy_after)
        self.assertEqual(energies, [5, 9, 11, 10, 9, 8])
        self.assertEqual(confirmed.estimator.snapshot(), provisional.estimator.snapshot())
        self.assertEqual((provisional.estimator.estimate, provisional.snapshot()["pending_value"]), (3, 5))
        observation = environment.observe()
        self.assertEqual((observation.t, observation.energy), (6, 8))
        old, new = confirmed.decide(observation), provisional.decide(observation)
        self.assertEqual((old.action, new.action), (Action.WORK, Action.CHARGE))
        self.assertEqual((old.model_snapshot["estimate"], new.model_snapshot["estimate"]), (3, 3))
        self.assertEqual((old.reserve_energy, new.reserve_energy), (8, 8))
        self.assertTrue(new.precaution_active)
        self.assertEqual(provisional.estimator.snapshot()["updates"], 0)


if __name__ == "__main__":
    unittest.main()
