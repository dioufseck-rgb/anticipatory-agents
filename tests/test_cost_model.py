"""Public measurement, deterministic confirmation, and isolation contracts."""

import unittest
from dataclasses import FrozenInstanceError, fields, replace

from anticipatory_agents.cost_model import PublicReceipt, WorkCostEstimator
from anticipatory_agents.world import Action, Environment, ModelSpec, Scenario


def work_receipt(cost=3, *, t=0, before=12, base_cost=1):
    """Build a successful public receipt with the requested measured decrease."""

    return PublicReceipt(
        t=t,
        action=Action.WORK,
        energy_before=before,
        energy_after=before - base_cost - cost,
        completed_work=True,
        brownout=False,
    )


class PublicReceiptTests(unittest.TestCase):
    def test_receipt_is_immutable_and_contains_only_public_measurements(self):
        receipt = work_receipt()
        self.assertEqual(
            {field.name for field in fields(receipt)},
            {"t", "action", "energy_before", "energy_after", "completed_work", "brownout"},
        )
        with self.assertRaises(FrozenInstanceError):
            receipt.energy_after = 100

    def test_measured_receipt_reconstructs_extra_cost_without_hidden_fields(self):
        environment = Environment(
            Scenario(
                name="public-measurement",
                family="test",
                initial_energy=8,
                actual_supply=(1,),
                forecast_supply=(0,),
                actual_work_cost=(5,),
                model=ModelSpec(base_cost=2),
            )
        )
        outcome = environment.step(Action.WORK)
        receipt = PublicReceipt(
            t=outcome.t,
            action=outcome.action,
            energy_before=outcome.energy_before,
            energy_after=outcome.energy_after,
            completed_work=bool(outcome.tasks),
            brownout=outcome.brownout,
        )
        estimator = WorkCostEstimator(base_cost=2, confirmations=1)
        event = estimator.observe(receipt)
        self.assertEqual(event["observed_cost"], 5)
        self.assertEqual(estimator.estimate, 5)


class ConfirmationTests(unittest.TestCase):
    def test_initial_snapshot_and_stable_measurement(self):
        estimator = WorkCostEstimator()
        before = estimator.snapshot()
        self.assertTrue(before["supported"])
        self.assertEqual(before["estimate"], before["initial_cost"])
        self.assertEqual(before["estimate"], 3)
        self.assertEqual((before["pending_value"], before["pending_count"]), (None, 0))
        self.assertEqual((before["confirmations"], before["lower"], before["upper"]), (2, 1, 7))

        event = estimator.observe(work_receipt(t=4))
        self.assertEqual(event["status"], "stable")
        self.assertEqual(event["t"], 4)
        self.assertEqual((event["previous_estimate"], event["estimate"]), (3, 3))
        self.assertEqual(event["observed_cost"], 3)
        self.assertEqual(event["revision"], 0)
        self.assertEqual(estimator.snapshot()["observations"], 1)

    def test_confirmation_uses_consecutive_work_samples_through_other_actions(self):
        estimator = WorkCostEstimator()
        first = estimator.observe(work_receipt(5))
        self.assertEqual(first["status"], "pending")
        self.assertEqual((first["pending_value"], first["pending_count"]), (5, 1))
        for t, action, before, after in (
            (1, Action.CHARGE, 6, 10),
            (2, Action.IDLE, 10, 9),
        ):
            before_snapshot = estimator.snapshot()
            event = estimator.observe(PublicReceipt(t, action, before, after, False, False))
            self.assertEqual(event["status"], "ignored")
            self.assertIsNone(event["observed_cost"])
            self.assertEqual(estimator.snapshot(), before_snapshot)

        event = estimator.observe(work_receipt(5, t=3, before=9))
        self.assertEqual(event["status"], "updated")
        self.assertEqual((event["previous_estimate"], event["estimate"]), (3, 5))
        self.assertEqual((event["pending_value"], event["pending_count"]), (None, 0))
        self.assertEqual((event["revision"], estimator.snapshot()["observations"]), (1, 2))

    def test_one_spike_is_not_adopted_and_return_to_current_cost_clears_it(self):
        estimator = WorkCostEstimator()
        self.assertEqual(estimator.observe(work_receipt(5))["status"], "pending")
        event = estimator.observe(work_receipt(3, t=1))
        self.assertEqual(event["status"], "stable")
        self.assertEqual((event["pending_value"], event["pending_count"]), (None, 0))
        self.assertEqual(estimator.snapshot()["updates"], 0)
        self.assertEqual(estimator.estimate, 3)
        self.assertEqual(estimator.observe(work_receipt(5, t=2))["status"], "pending")

    def test_persistent_shift_and_return_each_need_confirmation(self):
        estimator = WorkCostEstimator()
        statuses = []
        estimates = []
        revisions = []
        for t, cost in enumerate((5, 5, 5, 3, 3)):
            event = estimator.observe(work_receipt(cost, t=t))
            statuses.append(event["status"])
            estimates.append(event["estimate"])
            revisions.append(event["revision"])
        self.assertEqual(statuses, ["pending", "updated", "stable", "pending", "updated"])
        self.assertEqual(estimates, [3, 5, 5, 5, 3])
        self.assertEqual(revisions, [0, 1, 1, 1, 2])

    def test_different_candidate_restarts_confirmation(self):
        estimator = WorkCostEstimator(confirmations=3)
        for t, cost, pending_count in ((0, 5, 1), (1, 5, 2), (2, 4, 1), (3, 5, 1), (4, 5, 2)):
            event = estimator.observe(work_receipt(cost, t=t))
            self.assertEqual(event["status"], "pending")
            self.assertEqual((event["pending_value"], event["pending_count"]), (cost, pending_count))
            self.assertEqual(estimator.estimate, 3)
        self.assertEqual(estimator.observe(work_receipt(5, t=5))["status"], "updated")
        self.assertEqual(estimator.estimate, 5)

    def test_single_confirmation_adopts_immediately_in_both_directions(self):
        estimator = WorkCostEstimator(confirmations=1)
        for t, cost in enumerate((6, 2)):
            event = estimator.observe(work_receipt(cost, t=t))
            self.assertEqual(event["status"], "updated")
            self.assertEqual(event["estimate"], cost)
            self.assertEqual(event["revision"], t + 1)
            self.assertEqual((event["pending_value"], event["pending_count"]), (None, 0))

    def test_pending_state_and_snapshots_are_isolated_per_instance(self):
        first = WorkCostEstimator()
        second = WorkCostEstimator()
        first.observe(work_receipt(5))
        detached = first.snapshot()
        detached["estimate"] = 99
        detached["pending_count"] = 99
        self.assertEqual((first.estimate, first.snapshot()["pending_count"]), (3, 1))
        self.assertEqual((second.snapshot()["observations"], second.snapshot()["pending_value"]), (0, None))
        second.observe(work_receipt(5))
        first.observe(work_receipt(5, t=1))
        self.assertEqual((first.estimate, second.estimate), (5, 3))
        first.observe(work_receipt(8, t=2))
        self.assertFalse(first.supported)
        self.assertTrue(second.supported)


class CensoringAndSupportTests(unittest.TestCase):
    def test_brownout_and_incomplete_work_never_infer_cost_from_clamped_zero(self):
        estimator = WorkCostEstimator()
        estimator.observe(work_receipt(5))
        for receipt in (
            PublicReceipt(1, Action.WORK, 4, 0, False, True),
            PublicReceipt(2, Action.WORK, 7, 0, False, False),
        ):
            event = estimator.observe(receipt)
            self.assertEqual(event["status"], "censored")
            self.assertIsNone(event["observed_cost"])
            self.assertEqual((event["pending_value"], event["pending_count"]), (5, 1))
            self.assertEqual(estimator.estimate, 3)
        snapshot = estimator.snapshot()
        self.assertEqual((snapshot["observations"], snapshot["censored"], snapshot["violations"]), (1, 2, 0))
        self.assertTrue(estimator.supported)
        self.assertEqual(estimator.observe(work_receipt(5, t=3))["status"], "updated")

    def test_successful_work_at_exactly_zero_is_not_censored(self):
        estimator = WorkCostEstimator(confirmations=1)
        event = estimator.observe(work_receipt(5, before=6))
        self.assertEqual(event["status"], "updated")
        self.assertEqual(event["observed_cost"], 5)
        self.assertEqual((estimator.snapshot()["observations"], estimator.snapshot()["censored"]), (1, 0))

    def test_out_of_bounds_is_permanently_unsupported_and_clears_pending(self):
        for cost in (0, 8):
            with self.subTest(cost=cost):
                estimator = WorkCostEstimator()
                estimator.observe(work_receipt(5))
                event = estimator.observe(work_receipt(cost, t=1))
                self.assertEqual(event["status"], "unsupported")
                self.assertEqual(event["observed_cost"], cost)
                self.assertFalse(estimator.supported)
                self.assertEqual(estimator.estimate, 3)
                self.assertEqual((event["pending_value"], event["pending_count"]), (None, 0))
                self.assertEqual((estimator.snapshot()["observations"], estimator.snapshot()["violations"]), (1, 1))
                for t in (2, 3):
                    later = estimator.observe(work_receipt(5, t=t))
                    self.assertEqual(later["status"], "unsupported")
                self.assertEqual((estimator.estimate, estimator.snapshot()["updates"]), (3, 0))
                self.assertFalse(estimator.supported)
                self.assertEqual(estimator.snapshot()["violations"], 1)

    def test_supported_cost_boundaries_are_inclusive(self):
        estimator = WorkCostEstimator(confirmations=1)
        for t, cost in enumerate((1, 7)):
            event = estimator.observe(work_receipt(cost, t=t))
            self.assertEqual(event["status"], "updated")
            self.assertEqual(estimator.estimate, cost)
            self.assertTrue(estimator.supported)

    def test_nonwork_brownout_is_ignored_and_preserves_evidence(self):
        estimator = WorkCostEstimator()
        estimator.observe(work_receipt(5))
        before = estimator.snapshot()
        event = estimator.observe(PublicReceipt(1, Action.IDLE, 0, 0, False, True))
        self.assertEqual(event["status"], "ignored")
        self.assertEqual(estimator.snapshot(), before)

    def test_malformed_measurements_are_logged_and_never_adopted(self):
        invalid_fields = (
            {"t": -1},
            {"t": True},
            {"t": 1.5},
            {"action": "dance"},
            {"energy_before": -1},
            {"energy_before": True},
            {"energy_before": 12.5},
            {"energy_after": -1},
            {"energy_after": False},
            {"energy_after": 5.5},
            {"completed_work": 1},
            {"brownout": 0},
        )
        for overrides in invalid_fields:
            with self.subTest(overrides=overrides):
                estimator = WorkCostEstimator(confirmations=1)
                event = estimator.observe(replace(work_receipt(5), **overrides))
                self.assertEqual(event["status"], "unsupported")
                self.assertIsNone(event["observed_cost"])
                self.assertFalse(estimator.supported)
                self.assertEqual(estimator.estimate, 3)
                self.assertEqual(estimator.snapshot()["violations"], 1)
                self.assertEqual(estimator.snapshot()["observations"], 0)

    def test_missing_receipt_and_impossible_successful_energy_increase_are_unsupported(self):
        for receipt in (None, {"t": 0}, replace(work_receipt(), energy_after=13)):
            with self.subTest(receipt=receipt):
                estimator = WorkCostEstimator()
                self.assertEqual(estimator.observe(receipt)["status"], "unsupported")
                self.assertFalse(estimator.supported)
                self.assertEqual(estimator.snapshot()["violations"], 1)


class ConstructorValidationTests(unittest.TestCase):
    def test_constructor_rejects_invalid_types_and_ranges(self):
        for name in ("initial_cost", "base_cost", "lower", "upper", "confirmations"):
            for value in (True, 1.5, "3", None, -1):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    WorkCostEstimator(**{name: value})
        for values in (
            {"confirmations": 0},
            {"lower": 6, "upper": 2},
            {"initial_cost": 0},
            {"initial_cost": 8},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                WorkCostEstimator(**values)

    def test_zero_base_and_zero_extra_cost_can_be_explicitly_supported(self):
        estimator = WorkCostEstimator(initial_cost=0, base_cost=0, lower=0, upper=0)
        event = estimator.observe(work_receipt(0, before=0, base_cost=0))
        self.assertEqual(event["status"], "stable")
        self.assertEqual(event["observed_cost"], 0)
        self.assertTrue(estimator.supported)


if __name__ == "__main__":
    unittest.main()
