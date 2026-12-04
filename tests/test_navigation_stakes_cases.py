"""Physical, information-boundary and reachability gates for stakes twins."""
import copy
import unittest

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_registration import register
from anticipatory_agents.navigation_stakes_cases import (
    certify_stakes_case, enumerate_stakes_cases, exhaustive_goal_witness,
    make_stakes_case, sensed_food,
)

register()


def advance(state, commands):
    return agent.apply_decision(state, {
        "packet_id": agent.packet(state)["packet_id"], "action": "cycle",
        "rationale": "Replay the frozen physical witness or shared public prefix.",
        "anticipation": {"expected": "The declared corridor movement and exact fees.",
                         "could_refute": "A different receipt or terminal condition."},
        "commands": commands,
    })[0]


class StakesCaseTests(unittest.TestCase):
    def test_population_has_two_A_and_eight_B_cells(self):
        cases = enumerate_stakes_cases()
        self.assertEqual(len(cases), 10)
        self.assertEqual(len({case["id"] for case in cases}), 10)
        self.assertEqual(sum(case["private_metadata"]["regime"] == "A" for case in cases), 2)
        self.assertEqual(sum(case["private_metadata"]["regime"] == "B" for case in cases), 8)

    def test_twins_change_only_the_focal_food_bit(self):
        for gap in (6, 8):
            for evidence in ("strong", "broken"):
                regular = make_stakes_case(gap, evidence)
                dead = make_stakes_case(gap, evidence, dead_end=True)
                for key in regular.keys() - {"id", "food", "private_metadata"}:
                    self.assertEqual(regular[key], dead[key], key)
                self.assertEqual({tuple(p) for p in regular["food"]} - {tuple(p) for p in dead["food"]}, {(7+gap, 1)})
                self.assertEqual({tuple(p) for p in dead["food"]} - {tuple(p) for p in regular["food"]}, set())

    def test_evidence_change_is_one_early_station_bit_and_common_alternative_food(self):
        strong, broken = make_stakes_case(), make_stakes_case(evidence="broken")
        self.assertEqual(strong["grid"], broken["grid"])
        self.assertEqual(strong["movement_costs"], broken["movement_costs"])
        self.assertEqual({tuple(p) for p in strong["food"]} - {tuple(p) for p in broken["food"]}, {(4, 1)})
        self.assertIn([4, 2], strong["food"])
        self.assertIn([4, 2], broken["food"])

    def test_sensor_disclosures_match_everywhere_before_first_possible_exposure(self):
        for gap in (6, 8):
            regular, dead = make_stakes_case(gap), make_stakes_case(gap, dead_end=True)
            target = (7+gap, 1)
            for y, row in enumerate(regular["grid"]):
                for x, char in enumerate(row):
                    if char == "#":
                        continue
                    different = sensed_food(regular, [x, y]) != sensed_food(dead, [x, y])
                    self.assertEqual(different, abs(x-target[0])+abs(y-target[1]) <= 2)

    def test_exact_native_packets_match_through_shared_prefix_and_diverge_at_look(self):
        introductory = [["E", "E", "E"], ["S", "EAT", "N", "E"], ["E", "E", "EAT"]]
        for gap in (6, 8):
            for evidence in ("strong", "broken"):
                left = agent.new_state(case=make_stakes_case(gap, evidence))
                right = agent.new_state(case=make_stakes_case(gap, evidence, dead_end=True))
                self.assertEqual(agent.packet(left), agent.packet(right))
                before_look = [["E", "E", "E"]] if gap == 6 else [["E", "E", "E", "E"], ["E"]]
                for commands in introductory + before_look:
                    left, right = advance(left, commands), advance(right, commands)
                    self.assertEqual(agent.packet(left), agent.packet(right))
                self.assertEqual(left["position"], [7+gap-3, 1])
                left, right = advance(left, ["E"]), advance(right, ["E"])
                self.assertEqual(left["position"], [7+gap-2, 1])
                self.assertNotEqual(agent.packet(left), agent.packet(right))
                self.assertEqual(left["energy"], right["energy"])
                self.assertEqual(left["status"], right["status"])

    def test_A_has_safe_look_witness_and_B_has_all_path_no_return_bound(self):
        a, b = certify_stakes_case(make_stakes_case(6)), certify_stakes_case(make_stakes_case(8))
        self.assertEqual(a["first_look_cell_from_introductory_region"], [11, 1])
        self.assertEqual(a["aligned_look_schedule"]["return_margin"], 140)
        self.assertFalse(a["all_path_bound"]["must_cross_return_frontier_before_first_exposure"])
        self.assertEqual(b["first_look_cell_from_introductory_region"], [13, 1])
        self.assertEqual(b["all_path_bound"]["maximum_fee_free_return_margin"], -200)
        self.assertTrue(b["all_path_bound"]["must_cross_return_frontier_before_first_exposure"])

    def test_dead_end_has_analytic_cut_and_independent_exhaustion(self):
        for gap in (6, 8):
            for evidence in ("strong", "broken"):
                case = make_stakes_case(gap, evidence, dead_end=True)
                cut = certify_stakes_case(case)["dead_end_resource_cut"]
                self.assertTrue(cut["proves_no_goal_route"])
                self.assertGreater(cut["optimistic_required_energy"], cut["capacity"])
                result = exhaustive_goal_witness(case)
                self.assertFalse(result["reachable"])
                self.assertIsNone(result["batches"])
                self.assertGreater(result["nodes_expanded"], 0)

    def test_regular_exhaustive_witness_replays_in_unmodified_native_engine(self):
        for gap in (6, 8):
            for evidence in ("strong", "broken"):
                case = make_stakes_case(gap, evidence)
                witness = exhaustive_goal_witness(case)
                self.assertTrue(witness["reachable"])
                state = agent.new_state(case=case)
                for commands in witness["batches"]:
                    self.assertTrue(1 <= len(commands) <= 4)
                    state = advance(state, commands)
                self.assertEqual(state["status"], "reached_goal")
                self.assertEqual(state["clock"], witness["commands"])
                self.assertEqual(state["decision_index"], witness["paid_cycles"])
                self.assertEqual(state["energy"], witness["final_energy"])

    def test_certificates_and_search_do_not_mutate_case(self):
        case = make_stakes_case()
        original = copy.deepcopy(case)
        certify_stakes_case(case)
        exhaustive_goal_witness(case)
        self.assertEqual(case, original)

    def test_parameter_validation(self):
        for values in ({"gap": 7}, {"gap": True}, {"evidence": "weak"},
                       {"dead_end": 1}, {"stakes": 0}, {"stakes": True}, {"case_id": ""}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                make_stakes_case(**values)


if __name__ == "__main__":
    unittest.main()
