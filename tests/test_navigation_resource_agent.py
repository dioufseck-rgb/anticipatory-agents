import copy
import tempfile
import unittest
from pathlib import Path

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_cases import get_case
from anticipatory_agents.navigation_resource_registration import register
from anticipatory_agents.serialization import digest

register()


def choose(state, **fields):
    decision = {"packet_id": agent.packet(state)["packet_id"], "action": "cycle",
                "rationale": "Exercise a declared physical or evidential boundary.",
                "anticipation": {"expected": "The prepared commands and charged cycle.",
                                 "could_refute": "A different cost or food receipt."}, **fields}
    return agent.apply_decision(state, decision)


def corridor(*, energy=1000, food=None, goal=None, fee=20):
    case = get_case("gap6_regular")
    case.update(id="test-corridor", width=12, height=3,
                grid=["############", "#..........#", "############"],
                start=[1, 1], goal=goal or [10, 1], food=food or [[1, 1], [3, 1]],
                landmarks=[], initial_energy=energy, decision_fee=fee,
                movement_costs={"plain": 100, "rough": 125})
    return case


class ResourceAgentTests(unittest.TestCase):
    def test_pairs_hide_private_food_and_costs(self):
        for gap in (6, 8):
            a = agent.new_state(scenario=f"gap{gap}_regular")
            b = agent.new_state(scenario=f"gap{gap}_exception")
            self.assertEqual(agent.packet(a), agent.packet(b))
        case = get_case("gap6_regular")
        case["movement_costs"]["rough"] = 150
        case["id"] = "private-other"
        self.assertEqual(agent.packet(agent.new_state(case=case)), agent.packet(agent.new_state()))
        self.assertNotIn("case", agent.packet(a))

    def test_one_cycle_bundles_integration_capture_projection_and_movement(self):
        state = agent.new_state()
        before = copy.deepcopy(state)
        state, result = choose(state, updates={"integrate": True,
            "capture": [{"anchor": [1, 1], "offsets": [[0, 0]], "label": "source"}],
            "project": [{"pattern_id": "pattern-000", "anchor": [5, 1], "probability": .8}]},
            commands=["E", "E"])
        self.assertEqual(before["energy"], 1000)
        self.assertEqual(state["energy"], 730)
        self.assertEqual(result["decision_fee"], 20)
        self.assertEqual(len(state["forecasts"]), 1)
        self.assertEqual(len(state["forecast_resolutions"]), 1)
        self.assertEqual(state["forecasts"][0]["created_at_decision"], state["observations"][-1]["created_at_decision"])
        self.assertLess(state["forecasts"][0]["sequence"], state["observations"][-1]["sequence"])
        self.assertEqual(agent.summary(state)["ledger_residual"], 0)

    def test_prepared_eat_can_restore_at_exact_zero(self):
        state = agent.new_state(case=corridor(energy=220))
        state, result = choose(state, updates={"integrate": True}, commands=["E", "E", "EAT"])
        self.assertEqual([o["energy_after"] for o in state["observations"][1:]], [100, 0, 1000])
        self.assertEqual(state["status"], "active")
        self.assertEqual(result["executed_commands"], 3)

    def test_zero_at_food_without_prepared_eat_cannot_buy_fresh_cycle(self):
        state = agent.new_state(case=corridor(energy=220))
        state, _ = choose(state, commands=["E", "E"])
        self.assertEqual(state["position"], [3, 1])
        self.assertEqual(state["energy"], 0)
        self.assertEqual(state["status"], "stranded")

    def test_initial_unaffordable_state_is_terminal_without_a_free_meal(self):
        state = agent.new_state(case=corridor(energy=0))
        self.assertTrue(agent.packet(state)["done"])
        self.assertEqual(state["status"], "stranded")
        self.assertEqual(state["clock"], 0)
        self.assertEqual(state["events"], [])

    def test_arriving_at_goal_needs_no_future_fee_or_meal(self):
        state = agent.new_state(case=corridor(energy=220, goal=[3, 1]))
        state, _ = choose(state, commands=["E", "E", "EAT"])
        self.assertTrue(state["success"])
        self.assertEqual(state["energy"], 0)
        self.assertEqual(state["clock"], 2)
        self.assertEqual(len(state["events"][0]["dispatch_forecast"]), 3)
        self.assertEqual(len(state["events"][0]["observation_ids"]), 2)

    def test_actual_affordability_never_spends_negative_energy(self):
        state = agent.new_state(case=corridor(energy=210))
        state, _ = choose(state, commands=["E", "E"])
        self.assertEqual(state["position"], [2, 1])
        self.assertEqual(state["energy"], 90)
        self.assertEqual(state["observations"][-1]["failure"], "insufficient_energy")
        self.assertEqual(state["observations"][-1]["movement_cost"], 0)
        self.assertEqual(agent.summary(state)["ledger_residual"], 0)

    def test_cost_learning_requires_prior_experience_and_remains_explicit(self):
        state = agent.new_state()
        with self.assertRaises(ValueError):
            choose(state, updates={"learn_costs": ["rough"]})
        state, _ = choose(state, commands=["E", "E"])
        self.assertEqual(agent.current_execution_model(state)["costs"]["rough"], 100)
        state, _ = choose(state, updates={"learn_costs": ["rough"]}, commands=["E"])
        model = agent.current_execution_model(state)
        self.assertEqual(model["costs"]["rough"], 125)
        self.assertEqual(model["upper_costs"]["rough"], 125)
        self.assertEqual(len(model["evidence_ids"]), 2)
        self.assertEqual(state["execution_models"][0]["costs"]["rough"], 100)

    def test_raw_pending_disclosure_is_not_a_new_prediction(self):
        state = agent.new_state()
        state, _ = choose(state, updates={"integrate": True,
            "capture": [{"anchor": [1, 1], "offsets": [[0, 0]], "label": "source"}]}, commands=["E", "E"])
        self.assertNotIn("5,1", agent.current_map_model(state)["observed"])
        state, _ = choose(state, updates={"project": [{"pattern_id": "pattern-000", "anchor": [5, 1], "probability": .8}]})
        self.assertEqual(state["forecasts"], [])
        self.assertTrue(agent.current_map_model(state)["projections"][0]["claims"][0]["previously_disclosed"])

    def test_withdrawal_preserves_history_and_later_score(self):
        state = agent.new_state()
        state, _ = choose(state, updates={"integrate": True,
            "capture": [{"anchor": [1, 1], "offsets": [[0, 0]], "label": "source"}],
            "project": [{"pattern_id": "pattern-000", "anchor": [5, 1], "probability": .7}]})
        old = copy.deepcopy(state["forecasts"])
        state, _ = choose(state, updates={"withdraw": ["projection-000"]}, commands=["E", "E"])
        self.assertEqual(old, state["forecasts"])
        self.assertFalse(state["forecast_resolutions"][0]["projection_active_at_disclosure"])
        self.assertTrue(state["forecast_resolutions"][0]["correct"])

    def test_false_claim_probability_means_probability_of_food(self):
        state = agent.new_state()
        state, _ = choose(state, updates={"integrate": True,
            "capture": [{"anchor": [2, 1], "offsets": [[0, 0]], "label": "absence"}],
            "project": [{"pattern_id": "pattern-000", "anchor": [5, 1], "probability": .8}]})
        self.assertFalse(state["forecasts"][0]["food"])
        self.assertAlmostEqual(state["forecasts"][0]["probability"], .2)

    def test_invalid_cycle_rolls_back_fee_models_and_forecasts(self):
        state = agent.new_state()
        original = copy.deepcopy(state)
        with self.assertRaises(ValueError):
            choose(state, updates={"integrate": True,
                "capture": [{"anchor": [1, 1], "offsets": [[0, 0]], "label": "source"}],
                "project": [{"pattern_id": "pattern-000", "anchor": [999, 1], "probability": .8}]}, commands=["E"])
        self.assertEqual(state, original)

    def test_missing_food_does_not_interrupt_before_control_return(self):
        state = agent.new_state(case=corridor(food=[[1, 1], [9, 1]]))
        state, result = choose(state, updates={"integrate": True,
            "capture": [{"anchor": [1, 1], "offsets": [[0, 0]], "label": "source"}],
            "project": [{"pattern_id": "pattern-000", "anchor": [5, 1], "probability": .8}]},
            commands=["E", "E", "E", "E"])
        self.assertEqual(state["forecast_resolutions"][0]["returned_at_tick"], 2)
        self.assertEqual(state["events"][0]["after"]["tick"], 4)
        self.assertEqual(result["executed_commands"], 4)
        self.assertFalse(state["forecast_resolutions"][0]["correct"])

    def test_bridge_replay_is_exact_including_rejection(self):
        from anticipatory_agents import bridge
        from anticipatory_agents.serialization import read_json, write_json
        config = {"schema_version": 1, "domain": "navigation-resource",
                  "agent": {"id": "navigator", "budgets": {"diagnostics": 0, "model_revisions": 100, "plan_installations": 100}},
                  "scenario": {"name": "gap6_regular"}, "initialization": {}}
        with tempfile.TemporaryDirectory() as directory:
            session = Path(directory)/"session"
            bridge.start(session, config=config, provider="test")
            p = read_json(session/"public/request.json")
            decision = {"packet_id": p["packet_id"], "action": "cycle", "rationale": "Move under the public contract.",
                        "anticipation": {"expected": "A move.", "could_refute": "A failed move."}, "commands": ["E", "E"]}
            response = Path(directory)/"decision.json"
            write_json(response, decision)
            bridge.step(session, response, provider="test")
            bridge.step(session, response, provider="test")  # stale binding is retained.
            self.assertTrue(bridge.replay(session)["matched"])

    def test_literal_preparation_is_distinct_from_search_influence(self):
        state = agent.new_state()
        state, _ = choose(state, commands=["E", "E"])
        plan = agent.current_plan(state)
        self.assertEqual(plan["preparation"], "literal")
        self.assertFalse(plan["projection_influenced_path"])
        artifact = copy.deepcopy(plan)
        expected = artifact.pop("artifact_hash")
        self.assertEqual(digest(artifact), expected)


if __name__ == "__main__":
    unittest.main()
