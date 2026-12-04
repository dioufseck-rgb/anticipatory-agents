"""Shared lifecycle invariants independent of all three domain simulators."""

import copy
import unittest

from anticipatory_agents import kernel


def fixture():
    return {
        "agent_id": "kernel-fixture", "decision_index": 0, "clock": 0,
        "models": [{"id": "model-0", "parameter": [0]}], "active": "model-0",
        "belief": {"model_id": "model-0", "confidence": "provisional"},
        "plans": [{"id": "plan-0", "dependencies": {"model_id": "model-0"}}],
        "active_plan_id": "plan-0", "route_cursor": 3,
        "accepted_commands": [{"id": "binding-command", "amount": 3}],
        "plan_budget": 2, "plan_used": 1,
        "diagnostic_budget": 1, "diagnostic_used": 0,
        "revision_budget": 1, "revision_used": 0,
        "observations": [], "predictions": [], "memory": [], "events": [],
    }


def packet(state):
    return {"done": False, "packet_id": kernel.digest(state)}


def decision(state, action="move", **fields):
    return {"packet_id": packet(state)["packet_id"], "action": action,
            "rationale": "Exercise one domain-independent transaction.", **fields}


SCHEMA = kernel.DecisionSchema({"move": {"amount"}})
SLOT = kernel.ModelSlot("models", "active", "belief")


class KernelTransactionTests(unittest.TestCase):
    def test_preparation_precedes_action_and_counter_commits_after_finalization(self):
        original = fixture()
        order = []

        def prepare(working, chosen):
            order.append("prepare")
            working["predictions"].append({"clock": working["clock"] + chosen["amount"]})

        def move(working, chosen):
            order.append("action")
            self.assertEqual(working["predictions"], [{"clock": 4}])
            self.assertEqual(working["decision_index"], 0)
            working["clock"] += chosen["amount"]
            return {"clock": working["clock"]}

        def finish(working, before, chosen, result, request):
            order.append("finalize")
            self.assertEqual(before["clock"], 0)
            self.assertEqual(working["decision_index"], 0)
            working["events"].append(result.copy())

        changed, result = kernel.run_decision(
            original, decision(original, amount=4), packet_fn=packet,
            schema=SCHEMA, handlers={"move": move}, prepare=prepare, finalize=finish)
        self.assertEqual(order, ["prepare", "action", "finalize"])
        self.assertEqual((changed["clock"], changed["decision_index"]), (4, 1))
        self.assertEqual(changed["events"], [result])
        self.assertEqual(original, fixture())

    def test_failure_at_any_stage_discards_all_partial_changes(self):
        for failing_stage in ("prepare", "action", "finalize"):
            with self.subTest(stage=failing_stage):
                original = fixture()

                def mutate(working, stage):
                    working["models"][0]["parameter"].append(99)
                    working["accepted_commands"].clear()
                    if stage == failing_stage:
                        raise ValueError("injected failure")

                def prepare(working, chosen):
                    mutate(working, "prepare")

                def action(working, chosen):
                    mutate(working, "action")
                    return {"clock": 0}

                def finish(working, before, chosen, result, request):
                    before["models"][0]["parameter"].append(123)
                    mutate(working, "finalize")

                with self.assertRaisesRegex(ValueError, "injected failure"):
                    kernel.run_decision(
                        original, decision(original, amount=1), packet_fn=packet,
                        schema=SCHEMA, handlers={"move": action},
                        prepare=prepare, finalize=finish)
                self.assertEqual(original, fixture())

    def test_binding_and_schema_rejections_happen_before_callbacks(self):
        original = fixture()
        invalid = [
            decision(original, amount=1, unexpected=True),
            {**decision(original, amount=1), "packet_id": "old"},
            {**decision(original, amount=1), "action": ["move"]},
            {**decision(original, amount=1), "rationale": " "},
        ]

        def forbidden(*args):
            self.fail("an invalid envelope reached a domain callback")

        for chosen in invalid:
            with self.subTest(decision=chosen), self.assertRaises(ValueError):
                kernel.run_decision(original, chosen, packet_fn=packet,
                                    schema=SCHEMA, handlers={"move": forbidden},
                                    prepare=forbidden)
        self.assertEqual(original, fixture())

    def test_budget_failure_after_a_prediction_remains_atomic(self):
        original = fixture()
        original["diagnostic_used"] = original["diagnostic_budget"]
        before = copy.deepcopy(original)

        def prepare(working, chosen):
            working["predictions"].append({"value": 1})

        with self.assertRaisesRegex(ValueError, "diagnostic budget"):
            kernel.run_decision(
                original, decision(original, amount=1), packet_fn=packet, schema=SCHEMA,
                handlers={"move": lambda state, _: kernel.spend_budget(state, "diagnostic")},
                prepare=prepare)
        self.assertEqual(original, before)


class KernelOwnershipTests(unittest.TestCase):
    def test_candidate_adoption_and_plan_installation_are_distinct(self):
        state = fixture()
        old_plan = copy.deepcopy(state["plans"])
        commitments = copy.deepcopy(state["accepted_commands"])
        candidate = {"id": "model-1", "parameter": [7]}
        registered = kernel.register_model(state, SLOT, candidate)
        candidate["parameter"][0] = 999
        self.assertEqual(registered["parameter"], [7])
        self.assertEqual(state["active"], "model-0")
        kernel.adopt_model(state, SLOT, registered, belief={
            "model_id": "model-1", "confidence": "supported", "evidence_ids": ["setup-000"]})
        self.assertEqual(state["active"], "model-1")
        self.assertEqual(state["plans"], old_plan)
        self.assertEqual(state["accepted_commands"], commitments)
        self.assertEqual(state["route_cursor"], 3)
        prepared = {"id": "plan-1", "dependencies": {"model_id": "model-1"}}
        kernel.install_plan_artifact(state, prepared, reset_cursor=True)
        prepared["dependencies"]["model_id"] = "tampered"
        self.assertEqual(state["plans"][0], old_plan[0])
        self.assertEqual(state["plans"][1]["dependencies"]["model_id"], "model-1")
        self.assertEqual(state["accepted_commands"], commitments)
        self.assertEqual((state["plan_used"], state["route_cursor"]), (2, 0))

    def test_adoption_rejects_unknown_or_conflicting_artifact_identity(self):
        state = fixture()
        cases = [
            ({"id": "missing", "parameter": [1]}, None),
            ({"id": "model-0", "parameter": [99]}, None),
            (state["models"][0], {"model_id": "wrong"}),
        ]
        for model, belief in cases:
            with self.subTest(model=model, belief=belief), self.assertRaises(ValueError):
                kernel.adopt_model(state, SLOT, model, belief=belief)
            self.assertEqual(state, fixture())

    def test_evidence_references_check_existence_without_certifying_truth(self):
        state = fixture()
        state["observations"].append({"id": "observation-0", "value": 0})
        known = kernel.evidence_ids(state, ("observations", "plans"))
        self.assertEqual(known, {"setup-000", "observation-0", "plan-0"})
        ids = kernel.validate_evidence(["observation-0"], known)
        candidate = kernel.register_model(state, SLOT, {"id": "model-1", "parameter": [999]})
        kernel.adopt_model(state, SLOT, candidate, belief={
            "model_id": "model-1", "confidence": "supported", "evidence_ids": ids})
        self.assertEqual(state["belief"]["confidence"], "supported")
        self.assertNotIn("correct", state["belief"])
        for invalid in (["missing"], ["setup-000", "setup-000"], [["unhashable"]]):
            with self.subTest(ids=invalid), self.assertRaises(ValueError):
                kernel.validate_evidence(invalid, known)

    def test_self_and_memory_views_do_not_alias_their_inputs(self):
        state = fixture()
        details = {"dependencies": {"model_id": "model-0"}}
        record = kernel.append_memory(state, "prepared", clock_key="clock", timestamp_key="tick", **details)
        view = kernel.self_reference(state, {"models": ["model-0"]}, **details)
        details["dependencies"]["model_id"] = "changed"
        self.assertEqual(record["dependencies"]["model_id"], "model-0")
        self.assertEqual(view["dependencies"]["model_id"], "model-0")
        self.assertEqual(view["id"], view["self_reference"])
        self.assertEqual(view["represents"], state["agent_id"])


if __name__ == "__main__":
    unittest.main()
