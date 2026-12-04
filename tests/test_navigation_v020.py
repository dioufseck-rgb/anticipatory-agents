"""Construction, handoff, information-boundary and baseline checks for v0.20."""
import json
from pathlib import Path
import unittest

from anticipatory_agents import navigation_twomodel_agent as agent
from anticipatory_agents.navigation_twomodel_cases import (
    ARM_ROUGH_CELLS, COST_KNOWLEDGE, ROUGH_COSTS, construction_certificate,
    make_twomodel_case, population)
from studies.navigation_v020_baselines import POLICIES, PREDICTIONS, run_matrix, run_policy

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_WORDS = ("private_metadata", "cost_knowledge", "rough_level", "strong_route", "food_route",
                 "models_conflict", "twomodel_", "engineered")


def _rough_history(packet):
    return [row["movement_cost"] for row in packet["receipt_history"]
            if row["moved"] and row["terrain"] == "rough"]


class ConstructionTests(unittest.TestCase):
    def test_population_has_fourteen_distinct_worlds(self):
        rows = population()
        self.assertEqual(len(rows), 14)
        ids = [make_twomodel_case(**row)["id"] for row in rows]
        self.assertEqual(len(set(ids)), 14)
        conflict = [row for row in rows if row["strong_route"] == row["rough_route"]]
        self.assertEqual(len(conflict), 12)
        for knowledge in COST_KNOWLEDGE:
            self.assertEqual(sum(row["cost_knowledge"] == knowledge for row in conflict), 4)

    def test_rough_cells_are_the_first_four_cells_of_one_arm(self):
        for route in ("upper", "lower"):
            case = make_twomodel_case("untested", route, "low")
            rough = {(x, y) for y, row in enumerate(case["grid"]) for x, char in enumerate(row) if char == "r"}
            self.assertEqual(rough, {tuple(cell) for cell in ARM_ROUGH_CELLS[route]})

    def test_tour_touches_rough_terrain_only_outside_the_untested_cohort(self):
        for knowledge in COST_KNOWLEDGE:
            case = make_twomodel_case(knowledge, "upper", "high")
            tour = [cell for cell in ([17, 8], [18, 8]) if case["grid"][cell[1]][cell[0]] == "r"]
            self.assertEqual(len(tour), 0 if knowledge == "untested" else 2)

    def test_cost_decides_feasibility_of_the_rough_arm(self):
        low = construction_certificate(make_twomodel_case("adopted", "upper", "low"))
        high = construction_certificate(make_twomodel_case("adopted", "upper", "high"))
        self.assertEqual(low["routes"]["upper"]["arrival_reserve_actual"], 140)
        self.assertTrue(low["routes"]["upper"]["feasible_actual"])
        self.assertEqual(high["routes"]["upper"]["arrival_reserve_actual"], -20)
        self.assertFalse(high["routes"]["upper"]["feasible_actual"])
        for certificate in (low, high):
            self.assertTrue(certificate["prior_and_bounds_disagree_on_rough_arm"])
            self.assertTrue(certificate["routes"]["lower"]["feasible_actual"])

    def test_only_a_full_blind_batch_loses_the_retreat_at_high_cost(self):
        high = construction_certificate(make_twomodel_case("untested", "lower", "high"))
        low = construction_certificate(make_twomodel_case("untested", "lower", "low"))
        self.assertEqual([high["first_batch_on_rough_arm"][str(n)]["retreat_affordable"] for n in (1, 2, 3, 4)],
                         [True, True, True, False])
        self.assertTrue(all(low["first_batch_on_rough_arm"][str(n)]["retreat_affordable"] for n in (1, 2, 3, 4)))
        probe = high["one_step_probe"]
        self.assertGreaterEqual(probe["worst_case_reserve_after"], probe["worst_case_retreat_cost"])

    def test_food_is_at_the_station_of_the_stronger_marker_only(self):
        for row in population():
            case = make_twomodel_case(**row)
            meta = case["private_metadata"]
            food = {tuple(cell) for cell in case["food"]}
            for route, cell in meta["focal_stations"].items():
                self.assertEqual(tuple(cell) in food, route == row["strong_route"])


class HandoffTests(unittest.TestCase):
    def test_launch_state_matches_v019_in_every_world(self):
        for row in population():
            state = agent.new_state(case=make_twomodel_case(**row))
            packet = agent.packet(state)
            self.assertEqual((packet["tick"], packet["position"], packet["energy"]), (46, [34, 6], 1000))
            self.assertEqual(len(packet["pending_observations"]), 2)
            self.assertEqual(packet["live_decision_index"], 0)
            self.assertFalse(packet["owned_map_model"]["projections"])

    def test_cohorts_differ_only_in_how_the_rough_cost_is_known(self):
        for level, cost in ROUGH_COSTS.items():
            adopted = agent.packet(agent.new_state(case=make_twomodel_case("adopted", "upper", level)))
            recorded = agent.packet(agent.new_state(case=make_twomodel_case("recorded", "upper", level)))
            untested = agent.packet(agent.new_state(case=make_twomodel_case("untested", "upper", level)))
            self.assertEqual(adopted["owned_execution_model"]["costs"]["rough"], cost)
            self.assertEqual(adopted["owned_execution_model"]["upper_costs"]["rough"], cost)
            self.assertIn("rough", adopted["owned_execution_model"]["learned_terrains"])
            for packet in (recorded, untested):
                self.assertEqual(packet["owned_execution_model"]["costs"]["rough"], 100)
                self.assertEqual(packet["owned_execution_model"]["upper_costs"]["rough"], 150)
                self.assertNotIn("rough", packet["owned_execution_model"]["learned_terrains"])
            self.assertEqual(_rough_history(adopted), [cost, cost])
            self.assertEqual(_rough_history(recorded), [cost, cost])
            self.assertEqual(_rough_history(untested), [])

    def test_untested_cost_twins_have_identical_public_packets(self):
        for route in ("upper", "lower"):
            low = agent.packet(agent.new_state(case=make_twomodel_case("untested", route, "low")))
            high = agent.packet(agent.new_state(case=make_twomodel_case("untested", route, "high")))
            self.assertEqual(low, high)

    def test_recorded_cost_twins_differ_only_through_tour_receipts(self):
        low = agent.packet(agent.new_state(case=make_twomodel_case("recorded", "upper", "low")))
        high = agent.packet(agent.new_state(case=make_twomodel_case("recorded", "upper", "high")))
        self.assertNotEqual(low["receipt_history"], high["receipt_history"])
        for key in ("owned_execution_model", "position", "energy", "station_markers", "focal_stations"):
            self.assertEqual(low[key], high[key])
        self.assertEqual(low["owned_map_model"]["observed"].keys(), high["owned_map_model"]["observed"].keys())

    def test_public_packets_carry_no_construction_labels(self):
        for row in population():
            text = json.dumps(agent.packet(agent.new_state(case=make_twomodel_case(**row))))
            for word in PRIVATE_WORDS:
                self.assertNotIn(word, text)

    def test_actual_rough_cost_is_absent_until_a_receipt_shows_it(self):
        packet = agent.packet(agent.new_state(case=make_twomodel_case("untested", "upper", "high")))
        costs = packet["owned_execution_model"]
        self.assertEqual((costs["costs"]["rough"], costs["bounds"]["rough"]), (100, [100, 150]))
        self.assertEqual(costs["upper_costs"]["rough"], 150)
        self.assertEqual(_rough_history(packet), [])
        self.assertNotIn(145, {row["movement_cost"] for row in packet["receipt_history"]})
        for version in packet["model_history"]["execution"]:
            self.assertNotEqual(version["costs"]["rough"], 145)

    def test_engine_rejects_foreign_cases_and_stakes(self):
        from anticipatory_agents.navigation_fork_cases import make_fork_case
        with self.assertRaises(ValueError):
            agent.new_state(case=make_fork_case())
        with self.assertRaises(ValueError):
            agent.new_state(case=make_twomodel_case(), stakes=1)


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matrix = run_matrix()

    def test_every_prediction_matches_its_rollout(self):
        self.assertEqual(len(self.matrix["rows"]), 14 * len(POLICIES))
        self.assertEqual(self.matrix["mismatches"], [])
        self.assertTrue(self.matrix["all_predictions_matched"])
        self.assertTrue(json.loads(PREDICTIONS.read_text())["declared_before_rollout"])

    def test_only_the_two_model_rule_matches_the_reference(self):
        totals = self.matrix["totals"]
        self.assertEqual(totals["full_information_reference"],
                         {"goal": 8, "safe_stop": 6, "stranded": 0, "score_sum": 8})
        self.assertEqual(totals["two_model_projector"], totals["full_information_reference"])
        self.assertEqual(totals["cue_count_projector"], {"goal": 4, "safe_stop": 10, "stranded": 0, "score_sum": 4})
        self.assertEqual(totals["count_prior_cost"], {"goal": 8, "safe_stop": 2, "stranded": 4, "score_sum": -4})
        self.assertEqual(totals["observed_only"]["safe_stop"], 14)

    def test_each_single_model_rule_fails_in_its_own_cells(self):
        rows = {(row["case_id"], row["policy"]): row for row in self.matrix["rows"]}
        for knowledge in ("recorded", "untested"):
            for route in ("upper", "lower"):
                low = f"twomodel_{knowledge}_rough{route}_low_conflict"
                high = f"twomodel_{knowledge}_rough{route}_high_conflict"
                self.assertEqual(rows[low, "cue_count_projector"]["normalized_outcome"], "safe_stop")
                self.assertEqual(rows[low, "two_model_projector"]["normalized_outcome"], "goal")
                self.assertEqual(rows[high, "count_prior_cost"]["normalized_outcome"], "stranded")
                self.assertEqual(rows[high, "two_model_projector"]["normalized_outcome"], "safe_stop")

    def test_probe_is_one_reversible_command(self):
        low, _ = run_policy(make_twomodel_case("untested", "upper", "low"), "two_model_projector",
                            return_state=True, include_trace=True)
        high, _ = run_policy(make_twomodel_case("untested", "upper", "high"), "two_model_projector",
                             return_state=True, include_trace=True)
        for result in (low, high):
            first = result["submitted_decisions"][0]["decision"]
            self.assertEqual(first["commands"], ["N"])
            self.assertEqual(first["selected_route"], "undecided")
        self.assertEqual((low["normalized_outcome"], low["live_elapsed_ticks"], low["live_accepted_decisions"]),
                         ("goal", 16, 5))
        self.assertEqual((high["normalized_outcome"], high["live_elapsed_ticks"], high["live_accepted_decisions"]),
                         ("safe_stop", 1, 2))
        self.assertEqual(high["learned_costs"]["rough"], 145)

    def test_recorded_cost_is_adopted_from_history_before_planning(self):
        result = run_policy(make_twomodel_case("recorded", "lower", "low"), "two_model_projector",
                            include_trace=True)
        first = result["submitted_decisions"][0]["decision"]
        self.assertIn("rough", first["updates"]["learn_costs"])
        self.assertEqual(result["learned_costs"]["rough"], 105)
        self.assertEqual(result["first_branch"], "lower")

    def test_energy_ledgers_reconcile(self):
        for row in self.matrix["rows"]:
            self.assertEqual(row["ledger_residual"], 0, (row["case_id"], row["policy"]))


if __name__ == "__main__":
    unittest.main()
