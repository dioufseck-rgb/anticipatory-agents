"""Check frozen inputs, deterministic records and independent grid accounting."""

from collections import deque
import hashlib
import json
from pathlib import Path
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.navigation_bridge import read_json, write_json
from anticipatory_agents.experiment_navigation import check_frozen_plan, collect_live, aggregate
from anticipatory_agents.navigation_experiments import run_baselines


CARDINAL = ("N", "E", "S", "W")
DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))
PRIVATE_KEYS = {"case", "case_id", "layout", "scenario", "change_tick", "door_cell", "physical_history",
                "attempted_direction", "attempted_target", "actual_grid", "actual_rotation",
                "final_map_wrong_cells", "final_execution_model_correct", "outcome_predictions",
                "prediction_check_statuses"}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def free(case, position, tick):
    x, y = position
    if not (0 <= y < len(case["grid"]) and 0 <= x < len(case["grid"][0])):
        return False
    if case["grid"][y][x] == "#":
        return False
    return not (case["scenario"] in ("closure", "both") and tick >= case["change_tick"]
                and [x, y] == case["door_cell"])


def endpoint(case, position, command, tick):
    """Independent accounting; do not call navigation_world or agent physics."""
    require(free(case, position, tick), "invalid occupied cell")
    if command == "WAIT":
        return list(position)
    require(command in CARDINAL, "unknown physical command")
    turns = int(case["scenario"] in ("rotation", "both") and tick >= case["change_tick"])
    dx, dy = DELTAS[(CARDINAL.index(command) + turns) % 4]
    target = [position[0] + dx, position[1] + dy]
    return target if free(case, target, tick) else list(position)


def audit_observations(case, observations, expected, *, start=None, start_tick=0):
    position = list(case["start"] if start is None else start)
    tick, arrival = start_tick, None
    for observation in observations:
        require(arrival is None, "physical action after terminal goal")
        require(observation["tick"] == tick and observation["returned_at_tick"] == tick + 1, "physical clock mismatch")
        require(observation["from"] == position, "physical start-position mismatch")
        target = endpoint(case, position, observation["command"], tick)
        require(observation["to"] == target, "independent endpoint mismatch")
        require(observation["moved"] == (target != position), "movement flag mismatch")
        position, tick = target, tick + 1
        require(tick <= case["horizon"], "horizon exceeded")
        if position == case["goal"]:
            arrival = tick
    require(expected["success"] == (arrival is not None), "success accounting mismatch")
    require(expected["arrival_tick"] == arrival, "arrival accounting mismatch")
    require(expected["elapsed_ticks"] == tick and expected["final_position"] == position, "terminal state mismatch")
    require(arrival is not None or tick == case["horizon"], "nonterminal result")
    return len(observations)


def independent_optimum(case):
    """Layered reachable sets compute earliest arrival separately from BFS code."""
    reachable = {tuple(case["start"])}
    for tick in range(case["horizon"]):
        following = set()
        for position in reachable:
            for command in (*CARDINAL, "WAIT"):
                target = endpoint(case, position, command, tick)
                if free(case, target, tick + 1):
                    following.add(tuple(target))
        if tuple(case["goal"]) in following:
            return tick + 1
        reachable = following
    return None


def public_only(value):
    if isinstance(value, dict):
        require(not (set(value) & PRIVATE_KEYS), "private evaluator field in controller material")
        for item in value.values():
            public_only(item)
    elif isinstance(value, list):
        for item in value:
            public_only(item)


def old_sources_unchanged():
    count = 0
    with zipfile.ZipFile(ROOT / "history/anticipatory-agents-v0.6.zip") as archive:
        prefix = "anticipatory-agents-v0.6/"
        for name in archive.namelist():
            if not name.startswith(prefix):
                continue
            relative = name[len(prefix):]
            if (relative.startswith(("anticipatory_agents/", "tests/")) and relative.endswith(".py")
                    and relative != "anticipatory_agents/__init__.py"):
                require((ROOT / relative).read_bytes() == archive.read(name), "prior source changed: " + relative)
                count += 1
    return count


def run():
    plan = read_json(ROOT / "experiment_plan_v07.json")
    frozen = check_frozen_plan(plan)
    prior_count = old_sources_unchanged()
    live = read_json(ROOT / "results-navigation/live-pilot.json")
    baselines = read_json(ROOT / "results-navigation/baselines.json")
    reported = read_json(ROOT / "results-navigation/summary.json")
    cases = {case["id"]: case for case in plan["cases"]}
    require(len(live) == 8 and len(baselines) == 40, "wrong trajectory count")
    require(len({r["case_id"] for r in live}) == 8, "missing/duplicate live case")
    reproduced_live = collect_live(plan)
    require(reproduced_live == live, "live records or frozen branches do not reproduce")
    reproduced_baselines = []
    for case in plan["cases"]:
        reproduced_baselines.extend({**record, "case_id": case["id"], "layout": case["layout"], "scenario": case["scenario"]}
                                    for record in run_baselines(case))
    require(reproduced_baselines == baselines, "controls do not reproduce")
    expected_summary = aggregate(baselines, live)
    expected_summary["frozen_inputs"] = frozen
    require(expected_summary == reported, "aggregate does not reproduce")
    physical_ticks = branch_ticks = branches = scans = raw_attempts = public_files = 0
    for record in [*live, *baselines]:
        case, episode, result = cases[record["case_id"]], record["episode"], record["summary"]
        observations = episode["observations"]
        physical_ticks += audit_observations(case, observations, result)
        require(result["successful_moves"] == sum(o["moved"] for o in observations), "successful-move count")
        require(result["failed_moves"] == sum(o["command"] != "WAIT" and not o["moved"] for o in observations), "failed-move count")
        require(result["idle_ticks"] == sum(o["command"] == "WAIT" for o in observations), "idle count")
        for scan in episode["scans"]:
            scans += 1
            require(scan["sampled_at_tick"] == scan["returned_at_tick"], "scan timestamp")
            x, y = scan["position"]
            expected_cells = [{"x": px, "y": py, "blocked": not free(case, [px, py], scan["sampled_at_tick"])}
                              for py, row in enumerate(case["grid"]) for px in range(len(row))
                              if abs(x-px) + abs(y-py) <= 1]
            require(scan["cells"] == expected_cells, "scan geometry mismatch")
        if record.get("strategy") == "hindsight_optimal":
            require(result["arrival_tick"] == independent_optimum(case), "hindsight arrival is not independently optimal")
        else:
            require(result["diagnostics_used"] <= 4 and result["plan_installations"] <= 6
                    and result["model_revision_operations"] <= 8, "ordinary/current-state budget exceeded")
            require(result["diagnostics_used"] == result["map_scans"] + result["probes"], "diagnostic accounting")
            maps = {m["id"]: m for m in episode["map_models"]}
            executions = {m["id"]: m for m in episode["execution_models"]}
            belief = maps[result["final_map_belief"]["model_id"]]["grid"]
            wrong = sum((cell == ".") != free(case, [x, y], result["elapsed_ticks"])
                        for y, row in enumerate(belief) for x, cell in enumerate(row))
            require(result["final_map_wrong_cells"] == wrong, "final map correctness accounting")
            turns = executions[result["final_execution_belief"]["model_id"]]["quarter_turns"]
            truth = int(case["scenario"] in ("rotation", "both") and result["elapsed_ticks"] >= case["change_tick"])
            require(result["final_execution_model_correct"] == (turns == truth), "execution correctness accounting")
        for checkpoint in record.get("frozen_route_checks", []):
            for branch in checkpoint["branches"].values():
                branches += 1
                branch_ticks += audit_observations(case, branch["observations"], branch["summary"],
                                                   start=checkpoint["position"], start_tick=checkpoint["tick"])
    for assignment in plan["sessions"]:
        session = ROOT / assignment["session"]
        for path in sorted((session / "public").glob("*.json")):
            public_only(read_json(path))
            public_files += 1
        for attempt in sorted((session / "transcript").glob("attempt-*")):
            public_only(read_json(attempt / "request.json"))
            public_only(read_json(attempt / "result.json"))
            raw_attempts += 1
    verification = read_json(ROOT / "validation/v07-prelive-tests.json")
    require(verification["successful"] and verification["tests_run"] == 398, "full-suite gate mismatch")
    result = {"schema": "navigation-release-validation-v0.7", "successful": True,
        "frozen_inputs": frozen, "prior_runtime_and_test_files_unchanged": prior_count,
        "full_suite_tests_passed_before_freeze": verification["tests_run"],
        "live_episodes": len(live), "control_episodes": len(baselines),
        "replayed_raw_attempts": raw_attempts, "public_files_checked": public_files,
        "independent_physical_ticks_checked": physical_ticks, "scans_checked": scans,
        "frozen_route_branches_checked": branches, "branch_ticks_checked": branch_ticks,
        "independent_hindsight_optima_checked": 8,
        "reproduced_records": ["baselines.json", "live-pilot.json", "summary.json"],
        "fresh_llm_inference_repeated": False,
        "independent_transition_code": "Local direct occupancy/rotation accounting in this script; does not call navigation_world.",
        "html_browser_rendering_checked": False}
    write_json(ROOT / "VALIDATION.json", result)
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
