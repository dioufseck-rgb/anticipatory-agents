"""Tests of public projector information, native updates, and look timing."""
import copy
import unittest

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_planner import build_plan
from studies import navigation_v015_baselines as prior
from studies.navigation_v016_baselines import PROJECTORS, ProjectorPolicy, first_look, run_policy, station_projection_updates


def toy_case(*, missing=False):
    case = prior.make_on_path_control(4, legs=3)
    case["landmarks"] = [{"position": [x, 1], "label": "station"} for x in (1, 5, 9, 13)]
    if missing:
        case["food"].remove([9, 1])
    case["decision_fee"] = 20
    return case


def at_second_station(*, missing=False):
    state = agent.new_state(case=toy_case(missing=missing))
    p = agent.packet(state)
    state, _ = agent.apply_decision(state, prior._decision(p, {"integrate": True}, "Toy fixture prefix.", commands=["E"] * 4))
    return state


class InformationTests(unittest.TestCase):
    def test_needs_two_distinct_station_foods(self):
        p = agent.packet(agent.new_state(case=toy_case()))
        model, _, _ = prior.public_models(p)
        projected, updates = station_projection_updates(p, model, start=p["position"])
        self.assertNotIn("project", updates)
        self.assertEqual(projected["projections"], [])
        # Duplicating an observation ID is not a second landmark.
        model["observed"]["1,1"]["evidence_ids"].append("another-disclosure")
        self.assertNotIn("project", station_projection_updates(p, model, start=p["position"])[1])

    def test_native_projection_sources_and_local_plan_match(self):
        state = at_second_station()
        p = agent.packet(state)
        original = copy.deepcopy(p)
        policy = ProjectorPolicy("projector_commit")
        policy.start = [1, 1]
        d = policy.decide(p)
        self.assertEqual(p, original)
        self.assertEqual(d["execute"], 4)
        self.assertEqual([item["anchor"] for item in d["updates"]["project"]], [[9, 1], [13, 1]])
        model, execution, _ = prior.public_models(p)
        model, _ = station_projection_updates(p, model, start=[1, 1])
        expected = build_plan(model, execution, p["position"], p["goal"], energy=p["energy"]-p["decision_fee"],
                              capacity=p["capacity"], decision_fee=p["decision_fee"], batch_limit=4,
                              mode="conditional", cost_basis="upper", min_probability=0)
        actual, _ = agent.apply_decision(state, d)
        native = agent.current_plan(actual)
        self.assertEqual(native["commands"], expected["commands"])
        self.assertEqual(native["energy_trace"], expected["energy_trace"])
        self.assertEqual(native["initial_energy"], p["energy"]-p["decision_fee"])
        self.assertEqual(len(actual["forecasts"]), 2)
        self.assertEqual(actual["forecasts"][0]["source_cells"], [[5, 1]])
        self.assertEqual(agent.summary(actual)["ledger_residual"], 0)

    def test_refutation_is_withdrawn_and_not_reprojected(self):
        state = at_second_station(missing=True)
        policy = ProjectorPolicy("projector_commit")
        policy.start = [1, 1]
        state, _ = agent.apply_decision(state, policy.decide(agent.packet(state)))
        p = agent.packet(state)
        model, _, _ = prior.public_models(p)
        self.assertFalse(model["observed"]["9,1"]["food"])
        revised, updates = station_projection_updates(p, model, start=[1, 1])
        self.assertEqual(updates["withdraw"], ["projection-000"])
        self.assertFalse(revised["projections"][0]["active"])
        self.assertTrue(revised["projections"][1]["active"])
        self.assertNotIn("project", updates)
        self.assertNotIn("withdraw", station_projection_updates(p, revised, start=[1, 1])[1])

    def test_hidden_twins_have_identical_initial_and_shared_prefix_actions(self):
        for name in PROJECTORS:
            a = agent.new_state(case=toy_case())
            b = agent.new_state(case=toy_case(missing=True))
            pa, pb = ProjectorPolicy(name), ProjectorPolicy(name)
            # Initial packets and any common observations choose the same action.
            for _ in range(3):
                public_a, public_b = agent.packet(a), agent.packet(b)
                if public_a != public_b:
                    break
                da, db = pa.decide(public_a), pb.decide(public_b)
                self.assertEqual(da, db)
                a, _ = agent.apply_decision(a, da)
                b, _ = agent.apply_decision(b, db)
            self.assertNotEqual(agent.packet(a), agent.packet(b))


class LookTests(unittest.TestCase):
    def setUp(self):
        self.model = {"observed": {}, "projections": [
            {"active": True, "claims": [{"cell": [9, 1], "food": True}, {"cell": [13, 1], "food": True}]}]}

    def test_earliest_sensor_entry_including_meal_command(self):
        plan = {"world_path": [[5, 1], [5, 1], [6, 1], [7, 1], [8, 1], [9, 1], [10, 1], [11, 1], [12, 1], [13, 1]]}
        count, look = first_look(plan, self.model, 2)
        self.assertEqual(count, 3)
        self.assertEqual(look["target"], [9, 1])
        self.assertEqual(look["look_cell"], [7, 1])

    def test_disclosed_predictions_do_not_cause_repeated_short_looks(self):
        self.model["observed"]["9,1"] = {"food": True}
        plan = {"world_path": [[7, 1], [8, 1], [9, 1], [10, 1], [11, 1], [12, 1], [13, 1]]}
        count, look = first_look(plan, self.model, 2)
        self.assertEqual(count, 4)
        self.assertEqual(look["target"], [13, 1])
        self.assertEqual(look["look_cell"], [11, 1])

    def test_native_look_returns_exact_disclosure_and_integrates_it(self):
        state = at_second_station(missing=True)
        policy = ProjectorPolicy("projector_look")
        policy.start = [1, 1]
        d = policy.decide(agent.packet(state))
        self.assertEqual(d["execute"], 2)
        state, result = agent.apply_decision(state, d)
        self.assertEqual(state["position"], [7, 1])
        self.assertEqual(result["executed_commands"], 2)
        next_decision = policy.decide(agent.packet(state))
        self.assertIn("projection-000", next_decision["updates"]["withdraw"])

    def test_toy_native_rollouts_have_exact_energy_ledger(self):
        for name in PROJECTORS:
            result, state = run_policy(toy_case(), name, return_state=True)
            self.assertEqual(result["ledger_residual"], 0)
            self.assertEqual(result["rejected_submissions"], 0)
            self.assertTrue(result["success"])
            if name == "projector_commit":
                self.assertEqual(set(result["requested_batch_lengths"]), {4})


if __name__ == "__main__":
    unittest.main()
