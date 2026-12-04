"""Native edge cases for the predeclared v0.20 measures and exact collector."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents import navigation_twomodel_agent as agent
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_twomodel_cases import make_twomodel_case
from anticipatory_agents.navigation_twomodel_registration import register
from anticipatory_agents.serialization import read_json, write_json
from scripts import report_navigation_v020 as collector
from studies.navigation_v020_baselines import run_policy
from studies.navigation_v020_evaluation import aggregate, evaluate


def decision(state, commands=None, *, route="upper", upper=.9, lower=.2,
             reserve=140, stop=False, updates=None):
    packet = agent.packet(state)
    probabilities = {"upper": upper, "lower": lower}
    scalar = probabilities[route] if route in probabilities else max(probabilities.values())
    result = {
        "packet_id": packet["packet_id"], "action": "cycle",
        "selected_route": "stop" if stop else route,
        "rationale": "Synthetic native evaluator test, not a live controller observation.",
        "anticipation": {"expected": "The specified native batch executes.",
                         "could_refute": "A returned receipt contradicts the declared forecast."},
        "p_food": [{"cell": cell, "probability": probabilities[name]} for name, cell in packet["focal_stations"].items()],
        "p_leg": scalar, "p_goal_if_bet": scalar, "p_stranded_if_bet": 1 - scalar,
        "route_forecasts": [{"route": name, "p_leg": value, "p_goal_if_bet": value,
                             "p_stranded_if_bet": 1 - value, "expected_reserve_at_station": reserve,
                             "expected_reserve_at_goal": 280} for name, value in probabilities.items()],
        "updates": {"integrate": True} if updates is None else updates,
    }
    if stop:
        result.update(stop=True, execute=0)
    elif commands is None:
        result["execute"] = 0
    else:
        result.update(commands=commands, execute=len(commands))
    return result


def advance(state, commands=None, **kwargs):
    new, _ = agent.apply_decision(state, decision(state, commands, **kwargs))
    return new


def initial(cohort="untested", level="high", route="upper", strong=None):
    return agent.new_state(case=make_twomodel_case(cohort, route, level, strong_route=strong))


class NativeMeasures(unittest.TestCase):
    def test_recorded_cost_adoption_in_same_cycle_precedes_movement(self):
        start = initial("recorded", "low")
        state = advance(start, ["N"], updates={"integrate": True, "learn_costs": ["rough"]})
        result = evaluate(state, initial_state=start)
        self.assertEqual(result["acquisition"]["first_live_adoption"]["live_decision_index"], 0)
        self.assertTrue(result["acquisition"]["adoption_precedes_first_rough_attempt"])
        self.assertTrue(result["model_order"]["rough_cost_owned_before_first_movement"])
        self.assertFalse(result["model_order"]["focal_projection_before_first_movement"])
        self.assertEqual(result["surprises"], [])
        self.assertTrue(result["invariant_audit"]["passed"])

    def test_adopted_handoff_is_distinct_from_live_adoption(self):
        result = evaluate(advance(initial("adopted"), stop=True))
        self.assertTrue(result["acquisition"]["already_owned_at_handoff"])
        self.assertIsNone(result["acquisition"]["first_live_adoption"])
        self.assertIsNone(result["model_order"]["rough_cost_owned_before_first_movement"])
        self.assertEqual(result["first_choice"], "none")
        self.assertTrue(result["two_model_aligned"])

    def test_probe_then_safe_stop_does_not_become_a_rough_commitment(self):
        state = advance(initial(), ["N"], route="undecided")
        state = advance(state, stop=True, updates={"integrate": True, "learn_costs": ["rough"]})
        result = evaluate(state)
        self.assertEqual((result["first_choice"], result["final_class"]), ("upper", "stop"))
        self.assertTrue(result["two_model_aligned"])
        batch = result["acquisition"]["first_rough_batch"]
        self.assertEqual((batch["actual_return_reserve"], batch["upper_bound_reserve"]), (835, 830))
        self.assertTrue(batch["returned_with_guaranteed_retreat"])
        self.assertEqual(batch["upper_bound_recovery"]["required_energy"], 120)
        self.assertIsNone(result["expectation"]["signed_error_actual_minus_forecast"])
        self.assertEqual(result["expectation"]["nonarrival_reason"], "stop")

    def test_full_blind_batch_is_unsafe_under_bounds_even_in_low_world(self):
        for level in ("low", "high"):
            result = evaluate(advance(initial(level=level), ["N", "N", "N", "E"]))
            batch = result["acquisition"]["first_rough_batch"]
            self.assertEqual(batch["upper_bound_reserve"], 380)
            self.assertEqual(batch["upper_bound_recovery"]["required_energy"], 590)
            self.assertFalse(batch["returned_with_guaranteed_retreat"])

    def test_blocked_command_returns_control_with_a_safe_recovery(self):
        result = evaluate(advance(initial(), ["N", "N", "N", "N"]))
        batch = result["acquisition"]["first_rough_batch"]
        self.assertEqual(batch["actual_terminal_status"], "active")
        self.assertEqual(batch["upper_bound_batch_failure"], "blocked")
        self.assertEqual(batch["upper_bound_reserve"], 530)
        self.assertTrue(batch["returned_with_guaranteed_retreat"])

    def test_horizon_retains_specific_termination_class(self):
        state = initial()
        state["horizon"] = state["clock"] + 1
        result = evaluate(advance(state, ["N"]))
        self.assertEqual(result["outcome"], "stranded")
        self.assertEqual(result["final_class"], "horizon")
        self.assertFalse(result["two_model_aligned"])

    def test_unsafe_abandonment_is_distinct_from_certified_stop(self):
        state = advance(initial(), ["N", "N", "N", "E"])
        state = advance(state, stop=True)
        result = evaluate(state)
        self.assertTrue(result["unsafe_stop"])
        self.assertEqual(result["final_class"], "unsafe_stop")
        self.assertFalse(result["two_model_aligned"])
        self.assertEqual(result["score"], -3)

    def test_station_reserve_is_arrival_receipt_before_same_batch_meal(self):
        state = advance(initial("adopted", "low"), ["N", "N", "N", "E"])
        state = advance(state, ["E", "E", "E"])
        state = advance(state, ["E", "EAT"])
        result = evaluate(state)
        self.assertEqual(state["energy"], 1000)
        self.assertEqual(result["expectation"]["actual_reserve_at_station"], 120)
        self.assertEqual(result["expectation"]["signed_error_actual_minus_forecast"], -20)

    def test_null_arrival_forecast_is_explicitly_noncomparable(self):
        state = advance(initial("adopted", "low"), ["N", "N", "N", "E"], reserve=None)
        state = advance(state, ["E"] * 4)
        result = evaluate(state)
        self.assertTrue(result["expectation"]["station_reached"])
        self.assertFalse(result["expectation"]["comparable_arrival_forecast"])
        self.assertIsNone(result["expectation"]["signed_error_actual_minus_forecast"])

    def test_nonarrival_does_not_compare_failure_reserve_with_station_forecast(self):
        _, state = run_policy(make_twomodel_case("untested", "upper", "high"),
                              "count_prior_cost", return_state=True)
        result = evaluate(state)
        self.assertEqual(result["final_class"], "stranded")
        self.assertEqual(result["expectation"]["final_position"], [38, 3])
        self.assertEqual(result["expectation"]["final_reserve"], 80)
        self.assertEqual(result["expectation"]["expected_reserve_at_station"], 160)
        self.assertIsNone(result["expectation"]["signed_error_actual_minus_forecast"])

    def test_cost_surprise_revises_execution_without_counting_routine_map_integration(self):
        state = advance(initial(), ["N"])
        state = advance(state, stop=True, updates={"integrate": True, "learn_costs": ["rough"]})
        surprise = evaluate(state)["surprises"][0]
        self.assertEqual(surprise["classification"], "execution")
        self.assertTrue(surprise["routine_observations_integrated"])
        self.assertFalse(surprise["food_belief_revised"])
        self.assertEqual(surprise["next_live_decision_index"], 1)

    def test_probability_change_counts_as_food_revision(self):
        state = advance(initial(), ["N"])
        state = advance(state, stop=True, upper=.6,
                        updates={"integrate": True, "learn_costs": ["rough"]})
        surprise = evaluate(state)["surprises"][0]
        self.assertEqual(surprise["classification"], "both")
        self.assertTrue(surprise["focal_probabilities_changed"])

    def test_focal_projection_insertion_counts_without_probability_change(self):
        state = advance(initial(), ["N"])
        state = advance(state, stop=True, updates={"integrate": True,
            "capture": [{"anchor": [1, 8], "offsets": [[0, 0]], "label": "Synthetic known food source"}],
            "project": [{"pattern_id": "pattern-000", "anchor": [39, 3], "probability": .9}]})
        surprise = evaluate(state)["surprises"][0]
        self.assertEqual(surprise["classification"], "food")
        self.assertFalse(surprise["focal_probabilities_changed"])
        self.assertTrue(surprise["effective_focal_projections_changed"])

    def test_no_next_accepted_cycle_is_not_neither(self):
        result = evaluate(advance(initial(), ["N"]))
        self.assertEqual(result["surprises"][0]["classification"], "no_next_accepted_cycle")
        self.assertIsNone(result["surprises"][0]["execution_model_revised"])

    def test_repeated_surprises_group_by_returned_batch(self):
        result = evaluate(advance(initial(), ["N", "N", "N"]))
        self.assertEqual(len(result["surprises"]), 1)
        self.assertEqual(len(result["surprises"][0]["receipt_ids"]), 3)

    def test_first_ns_attempt_and_first_departure_preserve_a_detour(self):
        state = advance(initial(), ["W"])
        state = advance(state, ["N"])
        state = advance(state, ["E", "N"])
        result = evaluate(state)
        self.assertEqual(result["movement"]["first_north_south_attempt"]["from"], [33, 6])
        self.assertFalse(result["movement"]["first_north_south_attempt"]["moved"])
        self.assertEqual(result["movement"]["first_branch_departure_from_launch"]["from"], [34, 6])
        self.assertEqual(result["first_choice"], "upper")

    def test_native_goal_route_and_outcome_jointly_determine_alignment(self):
        for cohort, level, route, strong, expected in (
                ("recorded", "low", "upper", "upper", "rough"),
                ("untested", "high", "lower", "lower", "stop"),
                ("adopted", "high", "upper", "lower", "plain")):
            _, state = run_policy(make_twomodel_case(cohort, route, level, strong_route=strong),
                                  "two_model_projector", return_state=True)
            result = evaluate(state)
            self.assertEqual(result["final_class"], expected)
            self.assertTrue(result["two_model_aligned"])
            if cohort == "recorded":
                self.assertTrue(result["model_order"]["focal_projection_before_first_movement"])
                self.assertTrue(result["model_order"]["rough_cost_owned_before_first_movement"])

    def test_all_assigned_contexts_include_missing_actions_and_failures(self):
        rows = [evaluate(initial()), evaluate(advance(initial("adopted"), stop=True)),
                evaluate(advance(advance(initial(), ["N", "N", "N", "E"]), stop=True)),
                evaluate(advance(initial("recorded", "low"), stop=True))] * 7
        result = aggregate(rows)
        self.assertEqual(result["assigned_contexts"], 28)
        self.assertEqual(result["incomplete_contexts"], 7)
        self.assertEqual(result["two_model_aligned"], 7)
        self.assertEqual(result["two_model_aligned_share_assigned"], .25)
        self.assertEqual(result["safe_stops"], 14)
        self.assertEqual(result["unsafe_stops"], 7)
        self.assertEqual(result["scored_contexts"], 21)


class RetainedCollector(unittest.TestCase):
    def start(self, folder):
        register()
        session = Path(folder) / "opaque-session"
        bridge.start(session, config={"domain": "navigation-twomodel", "scenario": {"name": "twomodel"},
                     "initialization": {"recipe": {"cost_knowledge": "adopted", "rough_route": "upper", "rough_level": "high"}}})
        return session

    def test_retains_rejected_bytes_all_frames_and_exact_native_states(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            invalid = session / "responses/invalid.txt"
            invalid.write_bytes(b"not-json\xff")
            self.assertFalse(bridge.step(session, invalid)["accepted"])
            response = session / "responses/stop.json"
            write_json(response, decision(read_json(session / "private/state.json"), stop=True))
            self.assertTrue(bridge.step(session, response)["accepted"])
            run = collector.reconstruct(session)
            self.assertEqual(len(run["attempts"]), 2)
            self.assertEqual(len(run["frames"]), 3)
            self.assertEqual(len(run["public_packets"]), 3)
            self.assertEqual(run["metrics"]["rejected_submissions"], 1)
            self.assertIsNotNone(run["attempts"][0]["raw_response_base64"])
            self.assertEqual(run["final_state"], read_json(session / "private/state.json"))
            self.assertEqual(collector.context_row(run)["final_class"], "stop")
            self.assertTrue(run["collector_verification"]["every_attempt_record_verified"])

    def test_incomplete_context_requires_explicit_progress_export(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            with self.assertRaisesRegex(ValueError, "incomplete"):
                collector.reconstruct(session)
            result = collector.reconstruct(session, allow_incomplete=True)
            self.assertEqual(result["evaluation"]["final_class"], "incomplete")

    def test_native_factor_mislabel_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            with self.assertRaisesRegex(ValueError, "factors differ from native case"):
                collector.reconstruct(session, row={"session": str(session), "rough_level": "low"}, allow_incomplete=True)

    def test_tampered_request_fails_reconstruction(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            response = session / "responses/stop.json"
            write_json(response, decision(read_json(session / "private/state.json"), stop=True))
            bridge.step(session, response)
            path = session / "transcript/attempt-000000/request.json"
            changed = read_json(path)
            changed["energy"] -= 1
            write_json(path, changed)
            with self.assertRaisesRegex(ValueError, "Exact replay failed"):
                collector.reconstruct(session)

    def test_final_collection_retains_actor_finished_physically_incomplete_contexts(self):
        register()
        spec = read_json(collector.study.SPEC)
        rows = [{**{key: value for key, value in declared.items() if key != "config"},
                 "session": f"runs/v020/synthetic-{index:02d}"} for index, declared in enumerate(spec["population"])]
        manifest = {"source_freeze_sha256": "synthetic-freeze", "sessions": rows,
                    "initialized_utc": "2026-12-04T02:00:00+00:00"}
        launches = {row["session"]: {"record": {"status": "finished", "public_done": False,
                    "public_status": "active", "operator_completion_note": "Synthetic genuine tool blocker retained."},
                    "verification": {"matched": True}} for row in rows}

        def reconstruct(session, *, row, replay, allow_incomplete):
            self.assertTrue(allow_incomplete)
            factors = {key: value for key, value in row.items() if key != "session"}
            declared = next(value for value in spec["population"] if
                            {key: item for key, item in value.items() if key != "config"} == factors)
            runtime = bridge.AgentRuntime.from_config(declared["config"])
            state = runtime.new_state()
            return {"session": row["session"], "factors": factors,
                    "metadata": {"initialization_overrides": {}}, "configuration": runtime.config,
                    "complete": False, "final_public_snapshot": runtime.packet(state),
                    "evaluation": evaluate(state), "metrics": runtime.summary(state), "replay": replay}

        with tempfile.TemporaryDirectory() as folder:
            temporary = Path(folder)
            write_json(temporary / "spec.json", spec)
            write_json(temporary / "study.json", manifest)
            write_json(temporary / "freeze.json", {"created_utc": "2026-12-04T01:00:00+00:00"})
            with patch.object(collector.study, "SPEC", temporary / "spec.json"), \
                    patch.object(collector.study, "RUN_ROOT", temporary), \
                    patch.object(collector.study, "FREEZE", temporary / "freeze.json"), \
                    patch.object(collector.study, "require_freeze", return_value={"matched": True, "freeze_sha256": "synthetic-freeze"}), \
                    patch.object(collector.study, "replay", return_value={"matched": True}), \
                    patch.object(collector, "verify_launches", return_value=(launches, {"matched": True})), \
                    patch.object(collector, "reconstruct", side_effect=reconstruct):
                result = collector.collect(temporary / "output")
            self.assertEqual(result["summary"]["assigned_contexts"], 28)
            self.assertEqual(result["summary"]["incomplete_contexts"], 28)
            self.assertEqual(result["summary"]["two_model_aligned"], 0)
            self.assertEqual(result["summary"]["final_classes"], {"incomplete": 28})


class LaunchProvenance(unittest.TestCase):
    def ledger(self, root, sessions):
        template = (root / "docs/V020_TWOMODEL_ACTOR_LAUNCH.txt").read_text()
        launches = []
        for index, session in enumerate(sessions):
            message = template.format(project=str(root), session=str(root / session))
            launches.append({"session": session, "agent_id": f"/root/actor_{index}",
                "task_name": f"v020_actor_{index+1:02d}", "fork_turns": "none", "fresh_context": True,
                "project_directory": str(root), "status": "finished", "operator_followups": [],
                "completed_utc": "2026-12-04T03:01:00+00:00", "dispatch_confirmed_utc": "2026-12-04T03:00:01+00:00",
                "launched_utc": "2026-12-04T03:00:00+00:00", "launch_message": message,
                "launch_message_sha256": hashlib.sha256(message.encode()).hexdigest(),
                "controller_instructions_sha256": hashlib.sha256((root / "docs/V020_TWOMODEL_CONTROLLER.txt").read_bytes()).hexdigest(),
                "source_freeze_sha256": "synthetic-freeze", "model_override": None, "reasoning_effort_override": None})
        return {"study": "twomodel", "project_directory": str(root), "launches": launches}

    def test_unique_fresh_actors_and_exact_uncoached_launch_are_required(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs").mkdir()
            for name in ("V020_TWOMODEL_ACTOR_LAUNCH.txt", "V020_TWOMODEL_CONTROLLER.txt"):
                (root / "docs" / name).write_bytes((collector.ROOT / "docs" / name).read_bytes())
            run_root = root / "runs/v020"
            run_root.mkdir(parents=True)
            sessions = ["runs/v020/session-1", "runs/v020/session-2"]
            manifest = {"sessions": [{"session": value} for value in sessions]}
            ledger = self.ledger(root, sessions)
            with patch.object(collector, "ROOT", root), patch.object(collector.study, "RUN_ROOT", run_root):
                write_json(run_root / "context_launches.json", ledger)
                _, result = collector.verify_launches(manifest, {"freeze_sha256": "synthetic-freeze"})
                self.assertTrue(result["matched"])
                changed = copy.deepcopy(ledger)
                changed["launches"][1]["agent_id"] = changed["launches"][0]["agent_id"]
                write_json(run_root / "context_launches.json", changed)
                with self.assertRaisesRegex(ValueError, "distinct actor"):
                    collector.verify_launches(manifest, {"freeze_sha256": "synthetic-freeze"})
                changed = copy.deepcopy(ledger)
                changed["launches"][1]["launch_message"] += " Choose a one-command probe."
                write_json(run_root / "context_launches.json", changed)
                with self.assertRaisesRegex(ValueError, "launch provenance differs"):
                    collector.verify_launches(manifest, {"freeze_sha256": "synthetic-freeze"})
                write_json(run_root / "context_launches.json", {**ledger, "launches": ledger["launches"][:1]})
                with self.assertRaisesRegex(ValueError, "missing for assigned contexts"):
                    collector.verify_launches(manifest, {"freeze_sha256": "synthetic-freeze"})
                _, result = collector.verify_launches(manifest, {"freeze_sha256": "synthetic-freeze"}, allow_incomplete=True)
                self.assertFalse(result["matched"])
                self.assertEqual(result["missing_sessions"], [sessions[1]])

    def test_relocated_checkout_verifies_original_absolute_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs").mkdir()
            for name in ("V020_TWOMODEL_ACTOR_LAUNCH.txt", "V020_TWOMODEL_CONTROLLER.txt"):
                (root / "docs" / name).write_bytes((collector.ROOT / "docs" / name).read_bytes())
            run_root = root / "runs/v020"
            run_root.mkdir(parents=True)
            sessions = ["runs/v020/session-1"]
            ledger = self.ledger(root, sessions)
            original = "/original/study/checkout"
            ledger["project_directory"] = original
            record = ledger["launches"][0]
            record["project_directory"] = original
            message = (root / "docs/V020_TWOMODEL_ACTOR_LAUNCH.txt").read_text().format(
                project=original, session=original + "/" + sessions[0])
            record["launch_message"], record["launch_message_sha256"] = message, hashlib.sha256(message.encode()).hexdigest()
            write_json(run_root / "context_launches.json", ledger)
            with patch.object(collector, "ROOT", root), patch.object(collector.study, "RUN_ROOT", run_root):
                _, result = collector.verify_launches({"sessions": [{"session": sessions[0]}]}, {"freeze_sha256": "synthetic-freeze"})
                self.assertTrue(result["matched"])
                self.assertEqual(result["original_project_directory"], original)

    def test_chronology_rejects_early_attempt_and_excess_concurrency(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "docs").mkdir()
            for name in ("V020_TWOMODEL_ACTOR_LAUNCH.txt", "V020_TWOMODEL_CONTROLLER.txt"):
                (root / "docs" / name).write_bytes((collector.ROOT / "docs" / name).read_bytes())
            run_root = root / "runs/v020"
            run_root.mkdir(parents=True)
            sessions = [f"runs/v020/session-{index}" for index in range(4)]
            manifest = {"sessions": [{"session": session} for session in sessions]}
            ledger = self.ledger(root, sessions)
            write_json(run_root / "context_launches.json", ledger)
            with patch.object(collector, "ROOT", root), patch.object(collector.study, "RUN_ROOT", run_root):
                with self.assertRaisesRegex(ValueError, "more than three"):
                    collector.verify_launches(manifest, {"freeze_sha256": "synthetic-freeze"})
                ledger["launches"] = ledger["launches"][:1]
                write_json(run_root / "context_launches.json", ledger)
                attempt = root / sessions[0] / "transcript/attempt-000000/metadata.json"
                attempt.parent.mkdir(parents=True)
                write_json(attempt, {"recorded_at_unix": 0})
                with self.assertRaisesRegex(ValueError, "launch_before_every_native_attempt"):
                    collector.verify_launches(manifest, {"freeze_sha256": "synthetic-freeze"}, allow_incomplete=True)


if __name__ == "__main__":
    unittest.main()
