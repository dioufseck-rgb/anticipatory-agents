"""Synthetic unit paths for the rebuilt contract, not live study observations."""

import copy
import json
import unittest

from anticipatory_agents import steward_core as core
from anticipatory_agents.serialization import canonical


def initial(arm="two_models", memory=None, task_id="task-01", **kwargs):
    task = {"task_id": task_id, "position": 1, "prompt": "Repair the parser contract.",
            "base_commit": "base-" + task_id, "changed_files": [],
            "reference_functions": ["src/pkg/parser.py::parse"],
            "existing_functions": ["secret.py::do_not_show"],
            "fix_commit": "PRIVATE_REFERENCE_FIX", "kind_pair": "PRIVATE_KIND_PAIR",
            "oracle": "PRIVATE_ORACLE"}
    task.update(kwargs.pop("task_changes", {}))
    return core.new_state(task, arm, memory, prices={"suite": 200}, **kwargs)


def accept(state, kind="parser", functions=None, work=200):
    return core.transition(state, {"type": "ACCEPT", "kind": kind,
        "F1": {"functions": ["src/pkg/parser.py::parse"] if functions is None else functions, "p_hit": .8},
        "F2": {"work": work}, "F3": {"p_correct_merge": .8}})[0]


def cycle(state, commands):
    return core.transition(state, {"type": "CYCLE", "expectation": "Synthetic expected outcome.",
                                   "commands": commands})


def receive(state, effects, clean=True, status=None, failed=None, **extra):
    receipts = []
    for effect in effects:
        receipt = {"intent_id": effect["id"], "valid": True,
                   "status": status or ("pass" if clean else "fail"),
                   "output": "Retained synthetic fixture output.", **extra}
        if "forecast_id" in effect or effect["op"] == "trusted_grade":
            receipt.update(clean_pass=clean, failed_tests=failed or [])
        receipts.append(receipt)
    return core.transition(state, {"type": "RECEIPTS", "receipts": receipts})[0]


def precheck(state, request="MERGE", clean=True, missing=False):
    state, _ = core.transition(state, {"type": request})
    event = ({"type": "F4", "forecast": None, "missing_reason": "provider supplied no forecast"}
             if missing else {"type": "F4", "forecast": {"p_clean": .9, "failures": []}})
    state, effects = core.transition(state, event)
    return receive(state, effects, clean=clean, failed=[] if clean else ["tests/test_other.py::test_p"])


def finish(state, *, decision="CONFIRM", passed=True, f5=.7, end=True, missing=False):
    event = {"type": "DECIDE", "decision": decision,
             "F5": {"p_hidden_pass": f5}}
    if decision == "HAND_BACK":
        event["handoff"] = {"verified": ["Public check returned."], "assumed": ["Hidden behavior."]}
    if missing:
        event.update(F5=None, missing_reason="controller did not answer")
    state, effects = core.transition(state, event)
    state, _ = core.transition(state, {"type": "GRADE",
        "receipt": {"intent_id": effects[0]["id"], "valid": True,
                    "status": "pass" if passed else "fail", "clean_pass": passed,
                    "failed_tests": [] if passed else ["tests/hidden.py::test_contract"]},
        "reference_functions": ["src/pkg/parser.py::parse"],
        "candidate_functions": ["src/pkg/parser.py::parse"]})
    if end:
        state, _ = core.transition(state, {"type": "REVIEW_END"})
    return state


def world_entry(evidence, statement="A fact.", base_commit="base-task-01"):
    return {"subject": "parser", "statement": statement, "status": "Observed",
            "evidence": evidence, "base_commit": base_commit,
            "dependencies": ["src/pkg/parser.py"]}


class TerminalContract(unittest.TestCase):
    def test_diagnostic_work_returns_to_checked_decision_without_repeat_fee(self):
        state = precheck(accept(initial()))
        state, _ = core.transition(state, {"type": "DECIDE", "decision": "WORK"})
        state, effects = cycle(state, [{"op": "READ", "path": "src/pkg/parser.py"}])
        state = receive(state, effects)
        self.assertIn("ledger_rates", core.packet(state))
        state = finish(state)
        self.assertEqual(state["work"]["spent"], 42)
        self.assertEqual(len(state["prechecks"]), 1)

    def test_rejected_edit_keeps_check_valid_but_successful_edit_requires_recheck(self):
        state = precheck(accept(initial()))
        state, _ = core.transition(state, {"type": "DECIDE", "decision": "WORK"})
        state, effects = cycle(state, [{"op": "EDIT", "path": "missing.py", "content": "x=1"}])
        rejected = receive(state, effects, valid=False, status="rejected")
        self.assertEqual(finish(rejected)["outcome"]["score"], 1)
        changed = receive(state, effects)
        with self.assertRaisesRegex(core.ProtocolError, "candidate changed"):
            core.transition(changed, {"type": "DECIDE", "decision": "CONFIRM",
                                      "F5": {"p_hidden_pass": .8}})

    def test_confirm_path_costs_and_five_scores(self):
        start = initial()
        pristine = copy.deepcopy(start)
        state = accept(start, work=42)
        state, effects = cycle(state, [{"op": "READ", "path": "src/pkg/parser.py"}])
        state = receive(state, effects)
        state = finish(precheck(state))
        report = core.score_task(state)
        self.assertEqual(start, pristine, "pure transitions must not mutate inputs")
        self.assertEqual((state["work"]["spent"], state["precheck_work"]), (42, 42))
        self.assertEqual(report["outcome"]["score"], 1)
        self.assertTrue(report["all_common_scored"])
        self.assertEqual(report["common_forecasts"]["F2"]["loss"], 0)
        self.assertEqual(report["common_forecasts"]["F1"]["hit"], True)
        self.assertAlmostEqual(report["common_forecasts"]["F5"]["loss"], .09)
        self.assertEqual(state["memory"]["ledger"]["tasks"], [1, 1, 1, 1])

    def test_correct_handback_scores_joint_event_false(self):
        state = finish(precheck(accept(initial()), request="HAND_BACK"), decision="HAND_BACK")
        report = core.score_task(state)
        self.assertEqual(report["precheck_work"], 20)
        self.assertEqual(report["outcome"], {"hidden_pass": True, "confirmed": False,
                         "score": 0, "always_merge": 1, "never_merge": 0, "merge_when_right": 1})
        self.assertFalse(report["common_forecasts"]["F3"]["outcome"])
        self.assertAlmostEqual(report["common_forecasts"]["F3"]["loss"], .64)
        self.assertTrue(report["common_forecasts"]["F5"]["outcome"])
        self.assertEqual(state["memory"]["ledger"]["tasks"], [1, 1, 0, 0])

    def test_exhaustion_gets_free_check_and_forces_handback(self):
        state = accept(initial(work_reserve=40))
        state, effects = cycle(state, [{"op": "RUN", "scope": "file", "target": "tests/test_parser.py",
                                       "forecast": {"p_clean": .7, "failures": []}}])
        self.assertEqual(effects, [])
        self.assertEqual(state["phase"], "await_f4")
        self.assertTrue(state["force_hand_back"])
        self.assertEqual(state["precheck_work"], 40)
        state, effects = core.transition(state, {"type": "F4", "forecast": {"p_clean": .5, "failures": []}})
        self.assertEqual(state["work"]["spent"], 40)
        state = receive(state, effects)
        with self.assertRaisesRegex(core.ProtocolError, "forces hand-back"):
            core.transition(state, {"type": "DECIDE", "decision": "CONFIRM", "F5": {"p_hidden_pass": .9}})
        state = finish(state, decision="HAND_BACK")
        self.assertTrue(core.score_task(state)["all_common_scored"])

    def test_exhaustion_executes_only_affordable_prefix(self):
        state = accept(initial(work_reserve=47))
        state, effects = cycle(state, [{"op": "READ", "path": "a.py"},
            {"op": "EDIT", "path": "a.py", "old": "x", "new": "y"},
            {"op": "RUN", "scope": "file", "target": "tests/test_a.py",
             "forecast": {"p_clean": .5, "failures": []}}])
        self.assertEqual(len(effects), 2)
        self.assertEqual(state["phase"], "await_receipts")
        self.assertEqual(state["precheck_work"], 47)
        state = receive(state, effects)
        self.assertEqual(state["phase"], "await_f4")
        self.assertTrue(state["force_hand_back"])

    def test_resumed_work_keeps_first_cutoff_and_prices_second_check(self):
        state = precheck(accept(initial(), work=245), clean=False)
        self.assertEqual(state["precheck_work"], 20)
        state, _ = core.transition(state, {"type": "DECIDE", "decision": "WORK"})
        state, effects = cycle(state, [{"op": "EDIT", "path": "a.py", "old": "x", "new": "y"}])
        state = receive(state, effects)
        state = precheck(state)
        self.assertEqual(state["precheck_work"], 20)
        self.assertEqual(state["work"]["spent"], 245)
        self.assertEqual([row["price"] for row in state["prechecks"]], [0, 200])
        state = finish(state)
        report = core.score_task(state)
        self.assertFalse(report["common_forecasts"]["F4"]["outcome"])
        self.assertTrue(report["secondary_forecasts"][0]["outcome"])
        self.assertEqual(report["common_forecasts"]["F2"]["loss"], 0)

    def test_unaffordable_repeat_check_forces_handback_without_fake_receipt(self):
        state = precheck(accept(initial(work_reserve=100)))
        state, _ = core.transition(state, {"type": "DECIDE", "decision": "WORK"})
        state, _ = core.transition(state, {"type": "MERGE"})
        state, effects = core.transition(state, {"type": "F4", "forecast": {"p_clean": .9, "failures": []}})
        self.assertEqual(effects, [])
        self.assertEqual(state["phase"], "decision")
        self.assertTrue(state["force_hand_back"])
        self.assertEqual(len(state["prechecks"]), 1)
        state = finish(state, decision="HAND_BACK")
        self.assertEqual(state["work"]["spent"], 20)

    def test_missing_forecasts_remain_missing_when_grading_succeeds(self):
        state = finish(precheck(accept(initial()), missing=True), decision="HAND_BACK", missing=True)
        report = core.score_task(state)
        self.assertFalse(report["all_common_scored"])
        for code in ("F4", "F5"):
            self.assertIsNone(report["common_forecasts"][code]["forecast"])
            self.assertIsNone(report["common_forecasts"][code]["loss"])
        self.assertTrue(report["outcome"]["hidden_pass"])

    def test_absent_forecast_without_explicit_reason_is_rejected(self):
        state = accept(initial())
        state, _ = core.transition(state, {"type": "MERGE"})
        with self.assertRaises(core.ProtocolError):
            core.transition(state, {"type": "F4"})

    def test_changed_candidate_cannot_bypass_repeat_precheck(self):
        state = precheck(accept(initial()))
        state, _ = core.transition(state, {"type": "DECIDE", "decision": "WORK"})
        state, effects = cycle(state, [{"op": "EDIT", "path": "a.py", "content": "pass\n"}])
        state = receive(state, effects)
        state, _ = core.transition(state, {"type": "HAND_BACK"})
        with self.assertRaisesRegex(core.ProtocolError, "changed since"):
            core.transition(state, {"type": "DECIDE", "decision": "CONFIRM", "F5": {"p_hidden_pass": .9}})


class ForecastsAndLedger(unittest.TestCase):
    def test_nonexistent_syntactic_f1_is_accepted_and_scored_as_miss(self):
        state = accept(initial(), functions=["does_not_exist.py::absent"])
        self.assertEqual(state["phase"], "work")
        state = finish(precheck(state))
        record = core.score_task(state)["common_forecasts"]["F1"]
        self.assertFalse(record["hit"])
        self.assertAlmostEqual(record["loss"], .64)

    def test_f1_empty_guess_list_is_allowed_and_four_guesses_rejected(self):
        state = finish(precheck(accept(initial(), functions=[])))
        self.assertFalse(core.score_task(state)["common_forecasts"]["F1"]["hit"])
        with self.assertRaises(core.ProtocolError):
            accept(initial(), functions=["a.py::a", "a.py::b", "a.py::c", "a.py::d"])

    def test_usage_error_is_failed_clean_pass_not_void(self):
        state = accept(initial())
        state, effects = cycle(state, [{"op": "RUN", "scope": "file", "target": "tests/missing.py::missing",
                                       "forecast": {"p_clean": .8, "failures": []}}])
        state = receive(state, effects, clean=False, status="usage_error", exit_code=4)
        record = state["forecasts"][-1]
        self.assertEqual(state["phase"], "work")
        self.assertFalse(record["outcome"])
        self.assertAlmostEqual(record["loss"], .64)
        self.assertFalse(record["failure_set_match"])
        self.assertTrue(record["surprise"])

    def test_known_failure_set_can_be_correct_while_clean_pass_is_false(self):
        state = accept(initial())
        state, effects = cycle(state, [{"op": "RUN", "scope": "file", "target": "tests/test_p.py",
                                       "forecast": {"p_clean": .1, "failures": ["tests/test_p.py::test_p"]}}])
        state = receive(state, effects, clean=False, failed=["tests/test_p.py::test_p"])
        record = state["forecasts"][-1]
        self.assertTrue(record["failure_set_match"])
        self.assertFalse(record["surprise"])
        self.assertAlmostEqual(record["loss"], .01)

    def test_ledger_snapshot_precedes_current_outcome_and_ignores_handbacks(self):
        first = finish(precheck(accept(initial())))
        f5 = core.score_task(first)["common_forecasts"]["F5"]
        self.assertEqual(f5["ledger_snapshot"]["overall"], {"n": 0, "k": 0, "rate": .5})
        second = accept(initial(memory=core.export_memory(first), task_id="task-02"), kind="other")
        second = precheck(second)
        rates = core.packet(second)["ledger_rates"]
        self.assertAlmostEqual(rates["overall"]["rate"], 2/3)
        self.assertEqual(rates["kind"]["rate"], .5)
        second = finish(second, decision="HAND_BACK")
        f5 = core.score_task(second)["common_forecasts"]["F5"]
        self.assertAlmostEqual(f5["merge_comparisons"]["overall_midpoint"]["probability"], (.7 + 2/3)/2)
        self.assertAlmostEqual(f5["merge_comparisons"]["kind_midpoint"]["probability"], .6)
        self.assertEqual(second["memory"]["ledger"]["tasks"], [2, 2, 1, 1])
        third = finish(precheck(accept(initial(memory=core.export_memory(second), task_id="task-03"))), passed=False)
        self.assertEqual(third["memory"]["ledger"]["tasks"], [3, 2, 2, 1])
        self.assertEqual(core.score_task(third)["outcome"]["score"], -3)

    def test_threshold_tie_is_confirm_and_probability_values_are_validated(self):
        state = finish(precheck(accept(initial())), f5=.75)
        self.assertTrue(core.score_task(state)["common_forecasts"]["F5"]["merge_comparisons"]["stated"]["would_confirm"])
        with self.assertRaises(core.ProtocolError):
            core.transition(initial(), {"type": "ACCEPT", "kind": "a",
                "F1": {"functions": [], "p_hit": True}, "F2": {"work": 1}, "F3": {"p_correct_merge": .5}})

    def test_review_spends_separate_reserve_and_logs_review_run(self):
        state = finish(precheck(accept(initial())), end=False)
        spent = state["work"]["spent"]
        state, effects = cycle(state, [{"op": "RUN", "scope": "file", "target": "tests/test_parser.py",
                                       "view": "clean_base", "forecast": {"p_clean": .5, "failures": []}}])
        state = receive(state, effects)
        self.assertEqual(state["work"]["spent"], spent)
        self.assertEqual(state["review"]["spent"], 30)
        self.assertEqual(state["memory"]["ledger"]["forecasts"]["RUN"][0], 1)
        self.assertEqual(state["memory"]["ledger"]["tasks"][0], 1)


class MemoryContract(unittest.TestCase):
    def with_evidence(self, **kwargs):
        state = accept(initial(**kwargs))
        state, effects = cycle(state, [{"op": "READ", "path": "src/pkg/parser.py"}])
        return receive(state, effects), effects[0]["id"]

    def test_ordered_compaction_reuses_evidence_from_batch_start(self):
        state, receipt = self.with_evidence(memory_limit=3000, owned_limit=650)
        first = {"op": "ADOPT", "target": "world", "id": "old", "entry": world_entry([receipt], "x"*300)}
        state, _ = cycle(state, [first])
        replacement = {"op": "ADOPT", "target": "world", "id": "new", "entry": world_entry([receipt], "y"*300)}
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(core.ProtocolError, "owned memory"):
            cycle(state, [replacement, {"op": "ADOPT", "target": "world", "action": "delete", "id": "old"}])
        self.assertEqual(state, before)
        state, _ = cycle(state, [{"op": "ADOPT", "target": "world", "action": "delete", "id": "old"}, replacement])
        self.assertEqual(list(state["memory"]["owned"]["world"]), ["new"])
        self.assertEqual(state["memory"]["owned"]["world"]["new"]["evidence"], [receipt])
        self.assertEqual(state["rejected_memory_batches"], 0)
        adoptions = [receipt for receipt in state["receipts"].values() if receipt.get("op") == "ADOPT"]
        self.assertGreater(adoptions[-2]["memory_usage"]["free_owned_bytes"], adoptions[-1]["memory_usage"]["free_owned_bytes"])

    def test_new_same_batch_receipt_cannot_support_adoption(self):
        state = accept(initial())
        future_id = "%s/effect/%04d" % (state["task"]["task_id"], state["next_id"])
        event = {"type": "CYCLE", "expectation": "Read then claim.", "commands": [
            {"op": "READ", "path": "src/pkg/parser.py"},
            {"op": "ADOPT", "target": "world", "id": "fact", "entry": world_entry([future_id])}]}
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(core.ProtocolError, "batch start") as caught:
            core.transition(state, event)
        rejected = core.record_rejection(state, event, str(caught.exception))
        self.assertEqual(state, before)
        self.assertEqual(rejected["work"]["spent"], before["work"]["spent"])
        self.assertEqual(rejected["rejected_memory_batches"], 1)
        self.assertIn("evidence_view_digest", rejected["rejections"][0])
        self.assertEqual(core.replay(initial(), rejected["events"]), rejected)

    def test_notes_and_models_have_distinct_owned_forms_and_same_support(self):
        state, receipt = self.with_evidence(arm="notes")
        state, _ = cycle(state, [{"op": "ADOPT", "target": "notes", "action": "replace",
                                 "text": "Parser fact.", "evidence": [receipt]}])
        self.assertEqual(state["memory"]["owned"]["notes"]["evidence"], [receipt])
        with self.assertRaisesRegex(core.ProtocolError, "not owned"):
            cycle(state, [{"op": "ADOPT", "target": "world", "id": "x", "entry": world_entry([receipt])}])
        self.assertIn("ledger", state["memory"])

    def test_amnesic_has_ephemeral_models_and_exports_nothing(self):
        state, receipt = self.with_evidence(arm="amnesic")
        state, _ = cycle(state, [{"op": "ADOPT", "target": "world", "id": "x", "entry": world_entry([receipt])}])
        self.assertIn("x", core.packet(state)["memory"]["owned"]["world"])
        state = finish(precheck(state))
        self.assertIsNone(core.export_memory(state))
        self.assertNotIn("ledger", core.packet(state)["memory"])
        self.assertIsNone(core.score_task(state)["common_forecasts"]["F5"]["ledger_snapshot"])

    def test_changed_files_mark_claim_stale_until_new_evidence(self):
        state, receipt = self.with_evidence()
        entry = world_entry([receipt])
        state, _ = cycle(state, [{"op": "ADOPT", "target": "world", "id": "fact", "entry": entry}])
        state = finish(precheck(state))
        next_state = initial(memory=core.export_memory(state), task_id="task-02",
                             task_changes={"changed_files": ["src/pkg/parser.py"]})
        self.assertTrue(core.packet(next_state)["world_freshness"]["fact"]["stale"])
        next_state = accept(next_state)
        next_state, _ = cycle(next_state, [{"op": "ADOPT", "target": "world", "id": "fact", "entry": entry}])
        self.assertTrue(core.packet(next_state)["world_freshness"]["fact"]["stale"])
        next_state, effects = cycle(next_state, [{"op": "READ", "path": "src/pkg/parser.py"}])
        next_state = receive(next_state, effects)
        updated = world_entry([effects[0]["id"]], base_commit="base-task-02")
        next_state, _ = cycle(next_state, [{"op": "ADOPT", "target": "world", "id": "fact", "entry": updated}])
        self.assertFalse(core.packet(next_state)["world_freshness"]["fact"]["stale"])
        self.assertEqual(next_state["uses"][-1]["kind"], "declared_reverification")

    def test_canonical_bytes_and_explicit_engine_cache_compaction(self):
        state, receipt = self.with_evidence()
        state, _ = cycle(state, [{"op": "ADOPT", "target": "world", "id": "fact", "entry": world_entry([receipt], "é"*30)}])
        usage = core.memory_usage(state["memory"])
        self.assertEqual(usage["used_bytes"], len(canonical(state["memory"]).encode("utf-8")))
        self.assertEqual(usage["engine_used_bytes"] + usage["owned_used_bytes"], usage["used_bytes"])
        # A cached metadata object may be large; archived ownership of its ID
        # remains valid after cache eviction. Counts are unaffected.
        state = finish(precheck(state))
        incoming = core.export_memory(state)
        incoming["evidence"][receipt]["optional_cache"] = "x"*9000
        state = accept(initial(memory=incoming, task_id="task-02"))
        self.assertNotIn(receipt, state["memory"]["evidence"])
        state, _ = cycle(state, [{"op": "ADOPT", "target": "self", "id": "habit",
                                 "entry": {"statement": "Review assumptions.", "evidence": [receipt]}}])
        state, _ = cycle(state, [{"op": "ADOPT", "target": "self", "id": "habit2",
                                 "entry": {"statement": "Still cite the archived observation.", "evidence": [receipt]}}])
        self.assertEqual(state["memory"]["owned"]["self"]["habit2"]["evidence"], [receipt])


class ReplayAndBoundaries(unittest.TestCase):
    def test_json_roundtrip_and_replay_are_exact(self):
        start = initial()
        state = accept(start)
        state, effects = cycle(state, [{"op": "READ", "path": "src/pkg/parser.py"},
            {"op": "RUN", "scope": "file", "target": "tests/test_parser.py", "forecast": {"p_clean": .8, "failures": []}}])
        state = receive(state, effects)
        state = finish(precheck(state))
        restored = json.loads(canonical(state))
        self.assertEqual(core.replay(start, restored["events"]), restored)
        self.assertEqual(core.packet(state), core.packet(restored))

    def test_private_task_metadata_never_enters_public_packet(self):
        packet = canonical(core.packet(initial()))
        for private in ("PRIVATE_REFERENCE_FIX", "PRIVATE_KIND_PAIR", "PRIVATE_ORACLE", "secret.py::do_not_show"):
            self.assertNotIn(private, packet)
        self.assertNotIn("reference_functions", packet)
        self.assertNotIn("existing_functions", packet)

    def test_true_infrastructure_failure_voids_and_keeps_last_completed_memory(self):
        first = finish(precheck(accept(initial())))
        memory = core.export_memory(first)
        state = accept(initial(memory=memory, task_id="task-02"), kind="new_label")
        state, effects = cycle(state, [{"op": "RUN", "scope": "file", "target": "tests/test_parser.py",
                                       "forecast": {"p_clean": .9, "failures": []}}])
        state = receive(state, effects, clean=None, status="infrastructure_error", infrastructure_failure=True)
        self.assertEqual(state["phase"], "void")
        self.assertIsNone(state["outcome"])
        self.assertEqual(core.export_memory(state), memory)
        self.assertIsNone(state["forecasts"][-1]["loss"])

    def test_bad_receipt_identity_is_rejected_without_state_change(self):
        state, _ = cycle(accept(initial()), [{"op": "READ", "path": "a.py"}])
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(core.ProtocolError, "identifiers/order"):
            core.transition(state, {"type": "RECEIPTS", "receipts": [{"intent_id": "wrong", "valid": True}]})
        self.assertEqual(state, before)

    def test_packets_keep_common_and_recent_forecasts_only(self):
        state = accept(initial())
        for _ in range(8):
            state, effects = cycle(state, [{"op": "RUN", "scope": "file", "target": "tests/test_parser.py",
                                           "forecast": {"p_clean": .8, "failures": []}}])
            state = receive(state, effects)
        packet = core.packet(state)
        self.assertEqual(len(packet["receipts"]), 4)
        self.assertEqual(len(packet["forecasts"]), 7)  # F1-F3 plus four latest RUNs.
        self.assertEqual(packet["forecast_count"], 11)
        self.assertEqual(len(state["forecasts"]), 11)

    def test_twenty_label_season_preserves_counts_inside_engine_partition(self):
        memory = None
        for index in range(20):
            state = initial(memory=memory, task_id="t%02d" % index)
            label = ("label%02d-" % index) + "x"*40
            state = finish(precheck(accept(state, kind=label)))
            memory = core.export_memory(state)
        usage = core.memory_usage(memory)
        self.assertEqual(memory["ledger"]["tasks"], [20, 20, 20, 20])
        self.assertEqual(len(memory["ledger"]["kinds"]), 20)
        self.assertLessEqual(usage["engine_used_bytes"], usage["engine_allowance"])
        self.assertEqual(memory["ledger"]["forecasts"]["F1"][0], 20)
        with self.assertRaisesRegex(core.ProtocolError, "twenty"):
            accept(initial(memory=memory, task_id="extra"), kind="new twenty-first kind")

    def test_many_long_world_ids_and_all_forecast_types_fit_twenty_tasks(self):
        state = accept(initial(), kind="k00" + "x"*45)
        for index in range(35):
            state, _ = cycle(state, [{"op": "ADOPT", "target": "world", "id": "%02d" % index + "x"*78,
                "entry": {"subject": "x", "statement": "x", "status": "Unknown", "evidence": [],
                          "base_commit": "base-task-01", "dependencies": ["src/pkg/parser.py"]}}])
        memory = core.export_memory(finish(precheck(state)))
        for index in range(1, 20):
            state = accept(initial(memory=memory, task_id="t%02d" % index,
                                   task_changes={"changed_files": ["src/pkg/parser.py"]}),
                           kind="k%02d" % index + "x"*45)
            state, effects = cycle(state, [{"op": "RUN", "scope": "file", "target": "tests/test_parser.py",
                "forecast": {"p_clean": .712345678901234, "failures": []}}])
            state = receive(state, effects)
            state = precheck(state)
            state, _ = core.transition(state, {"type": "DECIDE", "decision": "WORK"})
            memory = core.export_memory(finish(precheck(state)))
        usage = core.memory_usage(memory)
        self.assertEqual(memory["ledger"]["tasks"], [20, 20, 20, 20])
        self.assertEqual(len(memory["owned"]["world"]), 35)
        self.assertLessEqual(usage["engine_used_bytes"], usage["engine_allowance"])


if __name__ == "__main__":
    unittest.main()
