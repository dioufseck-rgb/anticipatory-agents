import copy
import tempfile
import unittest
from pathlib import Path

from anticipatory_agents import navigation_learning_agent as agent
from anticipatory_agents.navigation_learning_cases import get_case, SCENARIOS, shortest_distance, validate_case
from anticipatory_agents.navigation_learning_planner import resolve_map
from anticipatory_agents.serialization import canonical, digest, read_json, write_json
from anticipatory_agents.navigation_learning_registration import register

register()


def open_case():
    return {"id": "test", "scenario": "regular_upper",
            "grid": ["############"] + ["#..........#"] * 5 + ["############"],
            "start": [2, 3], "goal": [10, 3], "horizon": 30, "sensor_radius": 2}


def choose(state, action, **fields):
    decision = {"packet_id": agent.packet(state)["packet_id"], "action": action,
                "rationale": "Test a concrete state transition.",
                "anticipation": {"expected": "The declared operation and its observations.",
                                 "could_refute": "A conflicting outcome or invalidated route."}, **fields}
    return agent.apply_decision(state, decision)


def integrated_source():
    state = agent.new_state(case=open_case())
    state, _ = choose(state, "revise_models", operation={"kind": "integrate"})
    state, _ = choose(state, "revise_models",
                      operation={"kind": "capture_patch", "bounds": [0, 1, 5, 5], "name": "observed local patch"})
    return state


def project(state, anchor=(5, 1), rotation=0):
    return choose(state, "revise_models", operation={
        "kind": "project", "pattern_id": "pattern-000", "target_anchor": list(anchor),
        "quarter_turns": rotation, "refuting_observation": "A transformed cell has different observed occupancy."})


class ConstructionTests(unittest.TestCase):
    def test_private_fixtures_have_equal_size_and_goal_distance(self):
        for name in SCENARIOS:
            case = get_case(name)
            self.assertEqual((len(case["grid"][0]), len(case["grid"])), (35, 9))
            self.assertEqual(sum(row.count(".") for row in case["grid"]), 177)
            self.assertEqual(shortest_distance(case), 48)

    def test_initial_public_packets_are_identical_and_incomplete(self):
        packets = [agent.packet(agent.new_state(scenario=name)) for name in SCENARIOS]
        self.assertTrue(all(p == packets[0] for p in packets))
        packet = packets[0]
        self.assertEqual(packet["map_views"]["counts"]["observed"], 1)
        self.assertEqual(packet["map_views"]["counts"]["unknown"], 314)
        self.assertEqual(len(packet["pending_observations"][0]["cells"]), 12)
        self.assertEqual(packet["installed_route"]["commands"], [])
        text = canonical(packet)
        for name in SCENARIOS:
            self.assertNotIn(name, text)
        self.assertNotIn('"case"', text)
        self.assertNotIn("opening_sequence", text)

    def test_integration_is_explicit_and_preserves_old_models_and_plan(self):
        state = agent.new_state()
        before = copy.deepcopy(state)
        updated, _ = choose(state, "revise_models", operation={"kind": "integrate"})
        self.assertEqual(state, before)
        self.assertEqual(updated["map_models"][0], state["map_models"][0])
        self.assertEqual(updated["plans"], state["plans"])
        self.assertEqual(agent.packet(updated)["map_views"]["counts"]["observed"], 12)
        self.assertEqual(agent.packet(updated)["pending_observations"], [])

    def test_capture_contains_only_observed_source_cells(self):
        state = integrated_source()
        pattern = agent.current_map_model(state)["patterns"][0]
        observed = agent.current_map_model(state)["observed"]
        self.assertEqual(len(pattern["cells"]), 13)
        for cell in pattern["cells"]:
            x, y = cell["source_position"]
            self.assertEqual(cell["blocked"], observed[f"{x},{y}"]["blocked"])
            self.assertTrue(cell["source_evidence_ids"])
        self.assertLess(len(pattern["cells"]), 25)

    def test_projection_is_prediction_and_never_promotes_to_observed(self):
        state = integrated_source()
        observed_before = copy.deepcopy(agent.current_map_model(state)["observed"])
        updated, _ = project(state)
        model = agent.current_map_model(updated)
        self.assertEqual(model["observed"], observed_before)
        self.assertTrue(updated["forecasts"])
        self.assertEqual(resolve_map(model)["5,3"]["status"], "predicted")
        self.assertTrue(resolve_map(model)["5,3"]["blocked"])

    def test_raw_passive_disclosure_disqualifies_forecast_before_integration(self):
        state = integrated_source()
        state, _ = choose(state, "probe_move", command="E")
        self.assertNotIn("5,3", agent.current_map_model(state)["observed"])
        self.assertIn("5,3", agent.raw_evidence(state))
        state, _ = project(state)
        self.assertFalse(any((p["x"], p["y"]) == (5, 3) for p in state["forecasts"]))
        target = next(c for c in agent.current_map_model(state)["projections"][0]["cells"]
                      if (c["x"], c["y"]) == (5, 3))
        self.assertTrue(target["previously_disclosed"])
        self.assertNotIn("forecast_id", target)

    def test_first_disclosure_preserves_wrong_forecast_and_integrated_fact_wins(self):
        state, _ = project(integrated_source())
        target = next(f for f in state["forecasts"] if (f["x"], f["y"]) == (5, 3))
        original = copy.deepcopy(target)
        previous_map = copy.deepcopy(agent.current_map_model(state))
        state, _ = choose(state, "probe_move", command="E")
        resolution = next(r for r in state["forecast_resolutions"] if r["forecast_id"] == target["id"])
        self.assertFalse(resolution["correct"])
        self.assertFalse(resolution["observed_blocked"])
        self.assertTrue(resolve_map(agent.current_map_model(state))["5,3"]["blocked"])
        state, _ = choose(state, "revise_models", operation={"kind": "integrate"})
        resolved = resolve_map(agent.current_map_model(state))["5,3"]
        self.assertEqual(resolved["status"], "observed")
        self.assertFalse(resolved["blocked"])
        self.assertEqual(next(f for f in state["forecasts"] if f["id"] == target["id"]), original)
        self.assertIn(previous_map, state["map_models"])

    def test_withdrawal_retains_forecasts_and_drops_operational_predictions(self):
        state, _ = project(integrated_source())
        old = copy.deepcopy(state["forecasts"])
        state, _ = choose(state, "revise_models",
                          operation={"kind": "withdraw", "projection_ids": ["projection-000"]})
        self.assertEqual(state["forecasts"], old)
        self.assertFalse(agent.current_map_model(state)["projections"][0]["active"])
        self.assertEqual(resolve_map(agent.current_map_model(state))["5,3"]["status"], "unknown")
        state, _ = choose(state, "probe_move", command="E")
        target = next(f for f in state["forecasts"] if (f["x"], f["y"]) == (5, 3))
        resolution = next(r for r in state["forecast_resolutions"] if r["forecast_id"] == target["id"])
        self.assertFalse(resolution["projection_active_at_disclosure"])
        self.assertFalse(resolution["correct"])

    def test_invalid_projection_rolls_back_forecasts_and_anticipation(self):
        state = integrated_source()
        before = copy.deepcopy(state)
        with self.assertRaises(ValueError):
            project(state, anchor=(10, 5))
        self.assertEqual(state, before)

    def test_captured_rotation_arithmetic_has_explicit_anchor(self):
        state, _ = project(integrated_source(), anchor=(8, 1), rotation=1)
        projection = agent.current_map_model(state)["projections"][0]
        target = next(c for c in projection["cells"] if c["source_position"] == [0, 3])
        self.assertEqual([target["x"], target["y"]], [6, 1])
        self.assertTrue(target["blocked"])

    def test_prediction_dependent_preparation_and_shadow(self):
        state, result = choose(project(integrated_source())[0], "replan", target=[5, 3], mode="explore")
        plan = result["plan"]
        self.assertEqual(plan["status"], "no_route")
        self.assertNotEqual(plan["shadow"]["status"], "no_route")
        self.assertTrue(plan["shadow_path_differs"])
        self.assertTrue(plan["shadow_reachability_differs"])

    def test_compatible_observation_does_not_replace_prepared_commands(self):
        state = agent.new_state(case=open_case())
        state, _ = choose(state, "revise_models", operation={"kind": "integrate"})
        state, _ = choose(state, "replan", target=[8, 3], mode="explore")
        plan = copy.deepcopy(agent.installed_plan(state))
        state, _ = choose(state, "advance", steps=1)
        state, _ = choose(state, "revise_models", operation={"kind": "integrate"})
        p = agent.packet(state)
        self.assertEqual(agent.installed_plan(state), plan)
        self.assertEqual(p["route_validity"]["status"], "valid")
        self.assertTrue(p["route_validity"]["snapshot_changed"])

    def test_failed_batch_stops_and_does_not_consume_later_items(self):
        state = agent.new_state()
        state, _ = choose(state, "revise_models", operation={"kind": "integrate"})
        state, _ = choose(state, "replan", target=state["goal"], mode="explore")
        state, result = choose(state, "advance", steps=4)
        self.assertEqual(state["position"], [3, 4])
        self.assertEqual(state["clock"], 3)
        self.assertEqual(state["route_cursor"], 3)
        self.assertEqual(len(result["observations"]), 3)
        self.assertFalse(result["observations"][-1]["moved"])
        self.assertEqual(agent.packet(state)["route_validity"]["status"], "invalid")

    def test_actual_goal_arrival_ends_batch(self):
        case = open_case()
        case["goal"] = [4, 3]
        state = agent.new_state(case=case)
        state, _ = choose(state, "revise_models", operation={"kind": "integrate"})
        state, _ = choose(state, "replan", target=[8, 3], mode="explore")
        state, _ = choose(state, "advance", steps=4)
        self.assertTrue(state["success"])
        self.assertEqual(state["clock"], 2)
        self.assertEqual(state["position"], [4, 3])
        self.assertTrue(agent.packet(state)["done"])

    def test_constructor_rejects_already_complete_case(self):
        case = open_case()
        case["goal"] = list(case["start"])
        with self.assertRaises(ValueError):
            validate_case(case)

    def test_sensor_contract_matches_custom_radius(self):
        case = open_case()
        case["sensor_radius"] = 1
        p = agent.packet(agent.new_state(case=case))
        self.assertIn("radius 1", p["contract"]["perception"])
        self.assertEqual(len(p["pending_observations"][0]["cells"]), 5)

    def test_required_prospective_anticipation_is_transactional(self):
        state = agent.new_state()
        before = digest(state)
        with self.assertRaises(ValueError):
            agent.apply_decision(state, {"packet_id": agent.packet(state)["packet_id"],
                "action": "probe_move", "command": "E", "rationale": "Missing prospective record."})
        self.assertEqual(digest(state), before)

    def test_common_bridge_records_rejections_and_replays(self):
        from anticipatory_agents import bridge
        config = {"schema_version": 1, "domain": "navigation-learning",
                  "scenario": {"name": "regular_upper"}, "initialization": {"case": open_case()}}
        with tempfile.TemporaryDirectory() as d:
            session = Path(d)
            bridge.start(session, config=config)
            bad = session / "responses/bad.json"
            bad.write_text('{"packet_id":"stale","action":"advance","steps":1,"rationale":"bad"}')
            self.assertFalse(bridge.step(session, bad)["accepted"])
            request = read_json(session / "public/request.json")
            response = session / "responses/good.json"
            write_json(response, {"packet_id": request["packet_id"], "action": "revise_models",
                "operation": {"kind": "integrate"}, "rationale": "Accept the actual observation.",
                "anticipation": {"expected": "Exact observed occupancy in the map.",
                                 "could_refute": "Contradictory sensor evidence."}})
            self.assertTrue(bridge.step(session, response)["accepted"])
            replay = bridge.replay(session)
            self.assertTrue(replay["matched"], replay)
            self.assertEqual(replay["accepted_decisions"], 1)
            self.assertEqual(replay["rejected_decisions"], 1)


if __name__ == "__main__":
    unittest.main()
