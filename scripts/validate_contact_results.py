"""Independently audit V0.8 records without executing any policy or runtime.

Only JSON records, frozen case inputs, and file bytes are read. The contact
world, planner, agent, and experiment runner are deliberately not imported.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PRIOR_SHA256 = "77b029726d0a9cecb63d3d7dc41b0681fc13107a255cafbc33593656d89fd723"
BASE = {"fast": 400, "cautious": 700}
WINDOW = {"fast": 20, "cautious": 120}
PRIVATE_KEYS = {"case", "scenario", "case_id", "true_delta_mm", "true_bias_mm",
                "physical_history", "extrapolated_contact_ms", "terrain_offset_mm",
                "terrain_cells", "body_change_move_index", "body_bias_mm"}


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def require(value, message):
    if not value:
        raise AssertionError(message)


def equal(actual, expected, label):
    require(actual == expected, f"{label}: observed {actual!r}, expected {expected!r}")


def keys_in(value):
    if isinstance(value, dict):
        return set(value).union(*(keys_in(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(keys_in(v) for v in value))
    return set()


def terrain(case):
    heights = [list(row) for row in case["heights_mm"]]
    if case["scenario"] in ("terrain", "both"):
        for x, y in case["terrain_cells"]:
            heights[y][x] += case["terrain_offset_mm"]
    return heights


def bias(case, index):
    return case["body_bias_mm"] if case["scenario"] in ("body", "both") and index >= case["body_change_move_index"] else 0


def free(case, position):
    x, y = position
    return 0 <= y < len(case["grid"]) and 0 <= x < len(case["grid"][0]) and case["grid"][y][x] == "."


def physics(case, position, command, index):
    """Separate implementation of the declared algebra and domain boundaries."""
    target = command["target"]
    require(sum(abs(a-b) for a, b in zip(target, position)) == 1, "nonadjacent physical command")
    equal(command["expected_contact_ms"], 300, "nominal contact time")
    equal(command["descent_speed_mm_per_ms"], 0.2, "descent speed")
    u, gait = command["target_delta_mm"], command["gait"]
    duration = BASE[gait] + round(0.5 * u * u)
    equal(command["stride_duration_ms"], duration, "commanded duration")
    result = {"from": list(position), "to": list(position), "target": list(target),
              "moved": False, "blocked": not free(case, target), "outcome": "blocked",
              "expected_contact_ms": 300, "actual_contact_ms": None,
              "contact_error_ms": None, "contact_direction": "no_contact",
              "recovery_required": False, "recovery_delay_ms": 0, "elapsed_ms": duration}
    if result["blocked"]:
        return result
    h = terrain(case)
    actual_delta = h[target[1]][target[0]] - h[position[1]][position[0]]
    residual = (u + bias(case, index) - actual_delta) / 0.2
    contact = 300 + residual
    if not 0 <= contact <= duration:
        result.update(outcome="outside_modeled_stroke", recovery_required=True,
                      recovery_delay_ms=600, elapsed_ms=duration + 600)
        return result
    recovery = abs(residual) > WINDOW[gait]
    result.update(to=list(target), moved=True, outcome="recovered_contact" if recovery else "landed",
                  actual_contact_ms=contact, contact_error_ms=residual,
                  contact_direction="early" if residual < 0 else "late" if residual > 0 else "on_time",
                  recovery_required=recovery, recovery_delay_ms=600 if recovery else 0,
                  elapsed_ms=duration + (600 if recovery else 0))
    return result


def expected_scan(case, position):
    x, y = position
    heights = terrain(case)
    return [{"x": a, "y": b, "blocked": case["grid"][b][a] == "#", "height_mm": heights[b][a]}
            for b, row in enumerate(case["grid"]) for a in range(len(row))
            if abs(a-x) + abs(b-y) <= 1]


def audit_plan(plan):
    equal(plan["artifact_hash"], digest({k: v for k, v in plan.items() if k != "artifact_hash"}), "plan artifact hash")
    if plan["status"] == "no_path":
        equal(plan["commands"], [], "no-path commands")
        return
    equal(plan["route_length"], len(plan["commands"]), "route length")
    equal(len(plan["world_path"]), len(plan["commands"]) + 1, "plan path length")
    total = 0
    for source, target, command in zip(plan["world_path"], plan["world_path"][1:], plan["commands"]):
        equal(command["predicted_from"], source, "planned source")
        equal(command["target"], target, "planned target")
        equal(sum(abs(a-b) for a, b in zip(source, target)), 1, "planned adjacency")
        cost = BASE[command["gait"]] + round(0.5 * command["target_delta_mm"] ** 2)
        equal(command["stride_duration_ms"], cost, "planned command duration")
        total += cost
    equal(plan["predicted_duration_ms"], total, "plan total duration")
    equal(plan["predicted_arrival_ms"], plan["created_at_ms"] + total, "plan predicted arrival")


def contact_metrics(observations):
    errors = [o["contact_error_ms"] for o in observations if o.get("actual_contact_ms") is not None]
    return {"contact_count": len(errors),
            "recovery_events": sum(bool(o.get("recovery_required")) for o in observations),
            "early_contacts": sum(e < 0 for e in errors), "late_contacts": sum(e > 0 for e in errors),
            "exact_contact_predictions": errors.count(0),
            "mean_absolute_contact_error_ms": sum(map(abs, errors))/len(errors) if errors else None,
            "max_absolute_contact_error_ms": max(map(abs, errors)) if errors else None}


def audit_summary(summary, case, observations, position, clock, moves, *, arrival=None):
    expected = {"success": arrival is not None, "arrival_ms": arrival,
                "elapsed_ms": clock, "final_position": position, "goal": case["goal"],
                "attempted_moves": moves, **contact_metrics(observations)}
    for key, value in expected.items():
        equal(summary[key], value, "summary " + key)


def audit_timeline(case, observations, diagnostics, expectations, plans, *, start=None,
                   start_ms=0, start_move_index=0):
    """Validate completed observations and paid evidence in chronological order."""
    position = list(case["start"] if start is None else start)
    clock, index, arrival = start_ms, start_move_index, None
    expect = {item["id"]: item for item in expectations}
    require(len(expect) == len(expectations), "duplicate expectation ids")
    plan_map = {item["id"]: item for item in plans}
    seen_expectations = set()
    for plan in plans:
        audit_plan(plan)
    timeline = [(o["returned_at_ms"], 0, o) for o in observations]
    timeline += [(d["sampled_at_ms"], 1, d) for d in diagnostics]
    timeline.sort(key=lambda item: (item[0], item[1]))
    for end, kind, item in timeline:
        require(arrival is None, "action after successful terminal arrival")
        require(clock < case["horizon_ms"], "action started after deadline")
        if kind == 1:
            equal(item["position"], position, "diagnostic position")
            equal(item["attempted_moves"], index, "diagnostic move index")
            if item["kind"] == "scan_heights":
                equal(item["evidence"], expected_scan(case, position), "height scan contents")
                equal(item["duration_ms"], 250, "height diagnostic duration")
            elif item["kind"] == "probe_body":
                equal(item["evidence"], {"vertical_bias_mm": bias(case, index)}, "body calibration contents")
                equal(item["duration_ms"], 250, "body diagnostic duration")
            else:
                equal(item["kind"], "privileged_current_truth", "known diagnostic kind")
                equal(item["evidence"], {"heights_mm": terrain(case), "vertical_bias_mm": bias(case, index)}, "privileged current truth")
                equal(item["duration_ms"], 0, "privileged diagnostic duration")
                equal(item["diagnostic_budget_charge"], 0, "privileged diagnostic charge")
            clock += item["duration_ms"]
        else:
            equal(item["from"], position, "movement starts at current position")
            if item["outcome"] in ("idle", "route_misaligned"):
                equal(item["to"], position, "idle position")
                equal(item["elapsed_ms"], 250, "idle duration")
                equal(item["moved"], False, "idle movement flag")
                equal(item["recovery_required"], False, "idle recovery flag")
                require("expectation_id" not in item, "idle invents contact expectation")
            else:
                equal(item["move_index"], index, "global physical move index")
                command = item["issued_command"]
                physical = physics(case, position, command, index)
                for key, value in physical.items():
                    equal(item[key], value, "physical " + key)
                equal(item["prediction_error_ms"], physical["contact_error_ms"], "prediction-error alias")
                plan = plan_map[item["plan_id"]]
                equal(command, plan["commands"][item["route_index"]], "immutable installed command")
                expectation = expect[item["expectation_id"]]
                require(expectation["id"] not in seen_expectations, "expectation used twice")
                seen_expectations.add(expectation["id"])
                equal(expectation["committed_at_ms"], clock, "prospective commitment time")
                equal(expectation["before_move_index"], index, "prospective move index")
                equal(expectation["command_sha256"], digest(command), "prospective command hash")
                equal(expectation["commitment_sha256"], digest({k: v for k, v in expectation.items() if k != "commitment_sha256"}), "expectation commitment hash")
                equal(expectation["predicted_from"], command["predicted_from"], "prospective source")
                equal(expectation["predicted_contact_position"], command["target"], "prospective contact location")
                equal(expectation["predicted_contact_ms"], 300, "prospective contact time")
                equal(expectation["dependencies"], plan["dependencies"], "expectation model dependencies")
                equal(expectation["plan_id"], item["plan_id"], "expectation plan id")
                equal(expectation["route_index"], item["route_index"], "expectation route index")
                anticipation = expectation["controller_anticipation"]
                if anticipation is not None:
                    actual = physical["contact_error_ms"]
                    predicted = anticipation["next_contact_error_ms"]
                    equal(item["controller_anticipation_check"], {
                        "predicted_error_ms": predicted, "actual_error_ms": actual,
                        "absolute_error_ms": None if actual is None else abs(actual-predicted)}, "controller anticipation check")
                else:
                    require("controller_anticipation_check" not in item, "uncommitted controller anticipation")
                position = physical["to"]
                index += 1
            clock += item["elapsed_ms"]
            if position == case["goal"] and clock <= case["horizon_ms"]:
                arrival = clock
        equal(end, clock, "chronological completion time")
    equal(seen_expectations, set(expect), "one commitment per physical attempt")
    return {"position": position, "clock": clock, "moves": index, "arrival": arrival,
            "observations": len(observations), "physical_attempts": len(expectations),
            "diagnostics": len(diagnostics)}


def audit_episode(case, record):
    equal(record["scenario"], case["scenario"], "record scenario")
    episode, reported = record["episode"], record["summary"]
    require(not (keys_in(episode) & PRIVATE_KEYS), "private fields in public episode")
    if record.get("strategy") != "current_truth_reference":
        require(not any(d["kind"] == "privileged_current_truth" for d in episode["diagnostics"]),
                "ordinary policy received privileged truth")
    result = audit_timeline(case, episode["observations"], episode["diagnostics"],
                            episode["expectations"], episode["plans"])
    for summary in (reported, episode["summary"]):
        audit_summary(summary, case, episode["observations"], result["position"], result["clock"], result["moves"], arrival=result["arrival"])
        equal(summary["diagnostics_used"], sum(d["kind"] != "privileged_current_truth" for d in episode["diagnostics"]), "charged diagnostic count")
        equal(summary["plan_installations"], len(episode["plans"]), "plan installation count")
        equal(summary["accepted_decisions"], len(episode["events"]), "accepted decision count")
        equal(summary["model_revisions"], sum(e["decision"]["action"] == "revise_models" for e in episode["events"]), "model revision count")
        equal(summary["rejected_decisions"], len(episode["invalid_decisions"]), "rejected decision count")
        require(summary["diagnostics_used"] <= 4 and summary["plan_installations"] <= 6 and summary["model_revisions"] <= 8, "ordinary count budget exceeded")
    require(result["arrival"] is not None or result["clock"] >= case["horizon_ms"], "episode is nonterminal")
    return result


def audit_branch(case, checkpoint, branch, prefix_observations):
    equal(branch["remaining_commands_at_checkpoint"],
          branch["installed_plan"]["commands"][branch["route_cursor_at_checkpoint"]:], "branch remaining commands")
    result = audit_timeline(case, branch["observations"], [], branch["expectations"],
                            [branch["installed_plan"]], start=checkpoint["position"],
                            start_ms=checkpoint["at_ms"], start_move_index=checkpoint["attempted_moves"])
    audit_summary(branch["summary"], case, prefix_observations + branch["observations"],
                  result["position"], result["clock"], result["moves"], arrival=result["arrival"])
    metrics = contact_metrics(branch["observations"])
    errors = [o["contact_error_ms"] for o in branch["observations"] if o.get("actual_contact_ms") is not None]
    future = {"success": result["arrival"] is not None, "arrival_ms": result["arrival"],
              "elapsed_from_checkpoint_ms": result["clock"] - checkpoint["at_ms"],
              "attempted_moves": result["moves"] - checkpoint["attempted_moves"],
              "first_two_contact_errors_ms": errors[:2], "all_contact_errors_ms": errors,
              **{k: metrics[k] for k in ("contact_count", "recovery_events", "mean_absolute_contact_error_ms", "max_absolute_contact_error_ms")}}
    for key, value in future.items():
        equal(branch["future_summary"][key], value, "branch future " + key)
    if branch["future_summary"]["stopped_reason"] is None:
        require(result["arrival"] is not None or result["clock"] >= case["horizon_ms"], "unstopped branch is nonterminal")
    return result


def preservation(root, plan):
    equal(sha(root/"history/anticipatory-agents-v0.7.zip"), PRIOR_SHA256, "exact previous release archive")
    equal(plan["prior_release_sha256"], PRIOR_SHA256, "frozen previous release hash")
    for name, expected in plan["source_sha256"].items():
        equal(sha(root/name), expected, "frozen source " + name)
    for session in plan["sessions"]:
        for filename, field in (("controller_assignment.txt", "assignment_sha256"), ("launcher_prompt.txt", "launcher_prompt_sha256")):
            equal(sha(root/session["session"]/filename), session[field], "frozen session " + filename)
    count = 0
    previous = root.parent/"anticipatory-agents-v0.7"
    with zipfile.ZipFile(root/"history/anticipatory-agents-v0.7.zip") as archive:
        prefix = "anticipatory-agents-v0.7/"
        for name in archive.namelist():
            if not name.startswith(prefix):
                continue
            relative = name[len(prefix):]
            if (relative.startswith(("anticipatory_agents/", "tests/")) and relative.endswith(".py")
                    and relative != "anticipatory_agents/__init__.py"):
                original = archive.read(name)
                equal((root/relative).read_bytes(), original, "previous runtime/test source " + relative)
                if previous.is_dir():
                    equal((previous/relative).read_bytes(), original, "restored previous source " + relative)
                count += 1
    return {"frozen_source_files": len(plan["source_sha256"]), "preserved_prior_python_files": count,
            "prior_archive_sha256": PRIOR_SHA256, "prior_restored_tree_also_checked": previous.is_dir()}


def run(root=ROOT, results_path=None, output=None):
    root = Path(root)
    results_path = Path(results_path) if results_path else root/"results-contact/results.json"
    output = Path(output) if output else root/"validation/v08-postrun-validation.json"
    counts, failures = Counter(), []
    report = {"schema": "contact-independent-validation-v0.8", "successful": False,
              "scope": "Independent algebra/record/hash audit; no runtime, planner or policy execution.",
              "failures": failures, "counts": counts}

    def check(label, operation):
        try:
            return operation()
        except Exception as exc:
            failures.append({"scope": label, "error": f"{type(exc).__name__}: {exc}"})
            return None

    plan = check("read frozen plan", lambda: read(root/"experiment_plan_v08.json"))
    results = check("read results", lambda: read(results_path))
    if plan is not None:
        report["preservation"] = check("frozen and prior source preservation", lambda: preservation(root, plan))
    if plan is not None and results is not None:
        cases = {case["id"]: case for case in plan["cases"]}
        check("condition coverage", lambda: equal(set(cases), {item["case_id"] for item in results["live"]}, "live case coverage"))
        check("live episode count", lambda: equal(len(results["live"]), len(plan["sessions"]), "fresh-context count"))
        check("control episode count", lambda: equal(len(results["controls"]), len(cases)*4, "control count"))
        expected_controls = {(cid, strategy) for cid in cases for strategy in
                             ("fixed_fast", "cautious_fixed", "residual_adaptive", "current_truth_reference")}
        check("control strategy coverage", lambda: equal({(r["case_id"], r["strategy"]) for r in results["controls"]}, expected_controls, "control pairs"))
        for group in ("controls", "live"):
            for number, record in enumerate(results[group]):
                label = f"{group}/{number}/{record.get('case_id')}/{record.get('strategy', 'LLM')}"
                case = cases.get(record["case_id"])
                if case is None:
                    failures.append({"scope": label, "error": "Unknown case id"})
                    continue
                audited = check(label, lambda c=case, r=record: audit_episode(c, r))
                counts[group + "_episodes"] += 1
                counts[group + "_successes"] += bool(record["summary"]["success"])
                if audited is not None:
                    for key in ("observations", "physical_attempts", "diagnostics"):
                        counts[key] += audited[key]
                for checkpoint in record.get("frozen_route_checks", []):
                    counts["checkpoints"] += 1
                    prefix = [o for o in record["episode"]["observations"] if o["returned_at_ms"] <= checkpoint["at_ms"]]
                    check(label + "/" + checkpoint["id"] + "/branch coverage",
                          lambda p=checkpoint: equal(set(p["branches"]), set(plan["design"]["checkpoint_branches"]), "checkpoint branch names"))
                    check(label + "/" + checkpoint["id"] + "/position",
                          lambda p=checkpoint, before=prefix, c=case: equal(p["position"], before[-1]["to"] if before else c["start"], "checkpoint position"))
                    check(label + "/" + checkpoint["id"] + "/move index",
                          lambda p=checkpoint, before=prefix: equal(p["attempted_moves"], sum("move_index" in o for o in before), "checkpoint move index"))
                    for branch_name, branch in checkpoint["branches"].items():
                        counts["branches"] += 1
                        checked = check(label + "/" + checkpoint["id"] + "/" + branch_name,
                                        lambda c=case, p=checkpoint, b=branch, before=prefix: audit_branch(c, p, b, before))
                        if checked is not None:
                            counts["branch_observations"] += checked["observations"]
                            counts["branch_physical_attempts"] += checked["physical_attempts"]
    report["successful"] = not failures
    report["counts"] = dict(counts)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if failures:
        raise AssertionError(f"{len(failures)} independent validation failures; see {output}")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.results, args.output), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
