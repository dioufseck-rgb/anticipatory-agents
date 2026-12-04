"""Plain-arm physics parity, channel removal and native exact replay."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import bridge as native_bridge
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents import navigation_plain_agent as plain
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents.navigation_plain_registration import register
from anticipatory_agents.navigation_resource_cases import make_case
from anticipatory_agents.serialization import read_json, write_json


def choose(api, state, **fields):
    return api.apply_decision(state, {"packet_id": api.packet(state)["packet_id"],
        "action": "cycle", "rationale": "Test one native literal command batch.",
        "anticipation": {"expected": "Declared motion and expenditure.",
                         "could_refute": "A movement or food receipt."}, **fields})


class PlainAgentTests(unittest.TestCase):
    def test_literal_physics_matches_base_and_cost_learning_survives(self):
        case = make_case(gap=9)
        p, b = plain.new_state(case), base.new_state(case)
        for index, commands in enumerate((["E", "E", "E", "E"], ["EAT", "E", "E", "E"], ["E", "E"])):
            updates = {"integrate": True}
            if index:
                updates["learn_costs"] = ["rough"]
            p, _ = choose(plain, p, commands=commands, updates=updates)
            b, _ = choose(base, b, commands=commands, updates=updates)
            for name in ("position", "energy", "clock", "status", "route_cursor", "observations"):
                self.assertEqual(p[name], b[name])
        self.assertEqual(plain.current_execution_model(p)["costs"]["rough"], 125)
        self.assertTrue(plain.summary(p, evaluator=True)["evaluation"]["energy_ledger"]["reconciles"])

    def test_all_sensor_receipts_and_geometry_are_public(self):
        state, _ = choose(plain, plain.new_state(make_case(gap=9)), commands=["E"] * 4)
        packet = plain.packet(state)
        self.assertEqual(packet["observations"], state["observations"])
        self.assertEqual(packet["geometry"]["grid"], state["case"]["grid"])
        self.assertEqual(packet["energy"], state["energy"])
        self.assertEqual(len(packet["pending_observations"]), 5)

    def test_removed_food_operations_and_search_are_atomic_errors(self):
        state = plain.new_state(make_case(gap=9))
        before = copy.deepcopy(state)
        for fields in ({"updates": {"capture": []}}, {"updates": {"project": []}},
                       {"updates": {"withdraw": []}}, {"plan": {"target": [5, 1]}},
                       {"execute": 1}):
            with self.assertRaises(ValueError):
                choose(plain, state, **fields)
            self.assertEqual(state, before)

    def test_public_surfaces_do_not_offer_removed_operations(self):
        state, _ = choose(plain, plain.new_state(make_case(gap=9)), commands=["E"])
        views = [plain.packet(state), plain.public_episode(state),
                 plain.organization(state), plain.summary(state)]
        for view in views:
            encoded = json.dumps(view)
            for forbidden in ("capture", "project", "withdraw", "conditional", "searched"):
                self.assertNotIn(forbidden, encoded)

    def test_stopping_keeps_original_unrestricted_semantics(self):
        case = make_case(gap=9)
        case.update(start=[12, 1], initial_energy=150)
        state, _ = choose(plain, plain.new_state(case), stop=True)
        self.assertEqual(state["status"], "stopped")
        self.assertEqual(state["energy"], 130)

    def test_hidden_exception_food_does_not_change_start_packet(self):
        self.assertEqual(plain.packet(plain.new_state(make_case(gap=9))),
                         plain.packet(plain.new_state(make_case(gap=9, exception=True))))

    def test_wrapped_bridge_exact_replay_and_runtime_restoration(self):
        register()
        original_runtime = native_bridge.AgentRuntime
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "opaque"
            config = {"schema_version": 1, "domain": "navigation-plain",
                      "scenario": {"name": "plain"},
                      "initialization": {"case": make_case(gap=9)}}
            bridge.start(session, config=config)
            self.assertIs(native_bridge.AgentRuntime, original_runtime)
            organization = read_json(session / "public/organization.json")
            self.assertEqual([op["name"] for op in organization["operations"]], ["cycle"])
            packet = read_json(session / "public/request.json")
            response = session / "responses/one.json"
            write_json(response, {"packet_id": packet["packet_id"], "action": "cycle",
                                  "rationale": "Stop safely.",
                                  "anticipation": {"expected": "Stopped.", "could_refute": "Bad contract."},
                                  "stop": True})
            self.assertTrue(bridge.step(session, response)["accepted"])
            self.assertTrue(bridge.replay(session)["matched"])
            self.assertIs(native_bridge.AgentRuntime, original_runtime)
            self.assertTrue(bridge.inspect(session)["request"]["done"])
            with self.assertRaises(ValueError):
                bridge.start(session, config=config)
            self.assertIs(native_bridge.AgentRuntime, original_runtime)


if __name__ == "__main__":
    unittest.main()
