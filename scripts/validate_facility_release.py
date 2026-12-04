"""Verify V0.6 tests, frozen inputs, exact replays, physical accounting and release outputs."""

from pathlib import Path
import hashlib
import io
import json
import sys
import traceback
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from anticipatory_agents.facility_agent import new_state
from anticipatory_agents.facility_bridge import read_json, write_json
from anticipatory_agents.facility_data import load_trace
from anticipatory_agents.experiment_facility import run, check_frozen_plan
from anticipatory_agents.facility_report import render
from scripts.plot_facility_results import plot


OUTPUTS = ("baselines.json", "live-pilot.json", "summary.json", "FINDINGS.md",
           "facility-models-report.html", "facility-results.png", "facility-trajectories.png")
FORBIDDEN_PUBLIC_KEYS = {"scenario", "trace", "source_value", "true_delay", "true_execution",
                         "final_delay_model_correct", "outcome_predictions", "ready_at"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def private_key_leaks(value, location="root"):
    result = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in FORBIDDEN_PUBLIC_KEYS:
                result.append(location + "." + key)
            result += private_key_leaks(item, location + "." + key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            result += private_key_leaks(item, location + f"[{index}]")
    return result


def legacy_checks():
    results = {}
    with zipfile.ZipFile(ROOT / "history/anticipatory-agents-v0.5.zip") as archive:
        for item in archive.infolist():
            relative = "/".join(item.filename.split("/")[1:])
            if not relative.startswith(("anticipatory_agents/", "tests/")) or not relative.endswith(".py"):
                continue
            if relative == "anticipatory_agents/__init__.py":
                continue
            local = ROOT / relative
            results[relative] = local.is_file() and local.read_bytes() == archive.read(item)
    return results


def physical_checks(record):
    s = record["summary"]
    observations = record["episode"]["observations"]
    errors = []
    for o in observations:
        balance = (o["grid_import_kwh"] + o["ac_discharge_kwh"] - o["background_served_kwh"]
                   - o["job_service_total_kwh"] - o["ac_charge_kwh"])
        soc = o["soc_before"] + .95 * o["ac_charge_kwh"] - o["ac_discharge_kwh"] / .95
        if abs(balance) > 2e-6 or abs(soc - o["soc_after"]) > 2e-6:
            errors.append(f"hour {o['hour']}: energy conservation")
        if not -1e-7 <= o["soc_after"] <= 4 + 1e-7 or o["grid_import_kwh"] > 1.8 + 1e-7:
            errors.append(f"hour {o['hour']}: physical limit")
        if o["job_service_total_kwh"] > 1 + 1e-7:
            errors.append(f"hour {o['hour']}: shared service capacity")
        components = o["energy_cost"] + o["exceedance_cost"] + o["throughput_cost"]
        if abs(components - o["total_cost"]) > 1e-9:
            errors.append(f"hour {o['hour']}: cost decomposition")
    if len(observations) != 24 or abs(s["released_work_kwh"] - s["job_service_kwh"] - s["end_backlog_kwh"]) > 2e-6:
        errors.append("hours or mandatory work conservation")
    credit = .171 * (s["end_soc_kwh"] - 2)
    if abs(s["adjusted_objective"] - (s["total_cost"] - credit)) > 1e-9:
        errors.append("terminal inventory accounting")
    for job in s["jobs"]:
        snapshots = [event for o in observations for event in o["deadline_events"] if event["job_id"] == job["id"]]
        if len(snapshots) != 1 or abs(snapshots[0]["shortfall_kwh"] - job["deadline_shortfall_kwh"]) > 1e-9:
            errors.append(job["id"] + ": immutable deadline snapshot")
    return {"passed": not errors, "errors": errors, "hours_checked": len(observations)}


def main():
    log = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    tests = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    plan = read_json(ROOT / "experiment_plan_v06.json")
    frozen = check_frozen_plan(plan)
    reproduction_error = None
    verification = ROOT / "verification-v0.6"
    try:
        reproduction = run(verification)
        plot(verification)
        render(verification)
    except Exception:
        reproduction = None
        reproduction_error = traceback.format_exc()
        log.write("\nReproduction failed:\n" + reproduction_error)
    matches = {name: bool(reproduction and sha(ROOT / "results-facility" / name) == sha(verification / name))
               for name in OUTPUTS}
    rows = load_trace(ROOT / "data/facility/trace.csv")
    public, initial, released = {}, {}, {}
    for case in plan["sessions"]:
        session = ROOT / case["session"]
        initial[case["session"]] = new_state(rows, scenario=case["scenario"], start_origin=1008,
                                             hours=24, agent_id="facility-agent") == read_json(session / "private/initial_state.json")
        leaks = []
        for path in sorted((session / "public").glob("*.json")):
            leaks += private_key_leaks(read_json(path), path.name)
        public[case["session"]] = {"passed": not leaks, "forbidden_key_leaks": leaks}
        episode = read_json(session / "public/episode.json")
        jobs = {job["id"]: job for job in episode["summary"]["jobs"]}
        released[case["session"]] = all(
            all(jobs[name]["release_hour"] <= p["created_at_hour"] for name in p["dependencies"]["known_job_ids"])
            and not p["policy_identity"]["future_release_jobs_provided"] for p in episode["plans"])
    legacy = legacy_checks()
    provenance = read_json(ROOT / "data/facility/provenance.json")
    data_checks = {"frozen_trace": sha(ROOT / "data/facility/trace.csv") == plan["trace_sha256"],
                   "frozen_source_excerpt": sha(ROOT / "data/energy/source_t1.tsf") == plan["source_excerpt_sha256"],
                   "prior_trace_prefix_preserved": (ROOT / "data/facility/trace.csv").read_bytes().startswith((ROOT / "data/energy/trace.csv").read_bytes()),
                   "prior_archive_exact": sha(ROOT / "history/anticipatory-agents-v0.5.zip") == plan["prior_release_sha256"]}
    physical = {}
    if reproduction:
        records = read_json(verification / "baselines.json") + read_json(verification / "live-pilot.json")
        physical = {f"{r['scenario']}/{r.get('strategy', r.get('label'))}": physical_checks(r) for r in records}
    result = {"version": "0.6.0", "tests_run": tests.testsRun,
              "tests_successful": tests.wasSuccessful(), "test_failures": len(tests.failures),
              "test_errors": len(tests.errors), "frozen_inputs": frozen,
              "reproduction": reproduction, "reproduction_error": reproduction_error,
              "exact_output_matches": matches, "public_projections": public,
              "initial_states_match_frozen_design": initial, "causal_plans_use_released_jobs_only": released,
              "physical_accounting": physical, "data_and_history": data_checks,
              "legacy_source_tests_unchanged": legacy,
              "browser_render_validation": "Unavailable in this environment; both scientific PNGs are visually inspected and HTML is structurally checked separately."}
    result["passed"] = bool(tests.wasSuccessful() and tests.testsRun == 331 and frozen["matched"]
        and reproduction and all(matches.values()) and all(initial.values())
        and all(v["passed"] for v in public.values()) and all(released.values())
        and physical and all(v["passed"] for v in physical.values())
        and all(data_checks.values()) and legacy and all(legacy.values()))
    write_json(ROOT / "VALIDATION.json", result)
    (ROOT / "validation/v06-release-tests.log").write_text(log.getvalue(), encoding="utf-8")
    print(json.dumps({"passed": result["passed"], "tests": tests.testsRun,
                      "frozen_files": frozen["source_files"], "exact_outputs": matches,
                      "legacy_files": len(legacy), "physical_trajectories": len(physical),
                      "validation": str(ROOT / "VALIDATION.json")}, indent=2))
    raise SystemExit(not result["passed"])


if __name__ == "__main__":
    main()
