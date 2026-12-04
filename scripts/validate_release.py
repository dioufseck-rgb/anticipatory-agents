"""Validate V0.5 source continuity, all six recorded episodes and exact outputs."""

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

from anticipatory_agents.experiment_decision import run
from anticipatory_agents.decision_bridge import read_json, write_json


OUTPUT_FILES = (
    "baselines.json", "live-pilot.json", "summary.json", "data-provenance.json",
    "FINDINGS.md", "decision-evidence-report.html",
)
EXPECTED_TEST_COUNT = 260


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def legacy_checks():
    comparisons = {}
    with zipfile.ZipFile(ROOT / "history/anticipatory-agents-v0.4.zip") as archive:
        for item in archive.infolist():
            parts = Path(item.filename).parts
            index = next((i for i, part in enumerate(parts)
                          if part in ("anticipatory_agents", "tests")), None)
            if index is None or not item.filename.endswith(".py"):
                continue
            relative = Path(*parts[index:])
            if relative.as_posix() in ("anticipatory_agents/__init__.py", "anticipatory_agents/__main__.py"):
                continue
            local = ROOT / relative
            comparisons[relative.as_posix()] = local.is_file() and local.read_bytes() == archive.read(item)
    return comparisons


def main():
    log = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    outcome = unittest.TextTestRunner(stream=log, verbosity=1).run(suite)
    plan = read_json(ROOT / "experiment_plan_v05.json")
    frozen = {name: sha(ROOT / name) == expected
              for name, expected in plan["source_sha256"].items()}
    assignments = {
        assigned["session"]: {
            "assignment": sha(ROOT / assigned["session"] / "controller_assignment.txt") == assigned["assignment_sha256"],
            "launcher_prompt": sha(ROOT / assigned["session"] / "launcher_prompt.txt") == assigned["launcher_prompt_sha256"],
        } for assigned in plan["sessions"]
    }
    complete = {}
    for assigned in plan["sessions"]:
        episode_path = ROOT / assigned["session"] / "public/episode.json"
        complete[assigned["session"]] = (episode_path.is_file()
                                        and read_json(episode_path)["summary"]["completed"])

    reproduced = None
    reproduction_error = None
    if all(complete.values()) and complete:
        try:
            reproduced = run(ROOT / "verification-v0.5")
        except Exception:
            reproduction_error = traceback.format_exc()
            log.write("\nReproduction failed:\n" + reproduction_error)
    else:
        reproduction_error = "At least one frozen live session is missing or incomplete."
        log.write("\n" + reproduction_error + "\n")

    matches = {}
    for filename in OUTPUT_FILES:
        expected = sha(ROOT / "results-v0.5" / filename)
        actual = sha(ROOT / "verification-v0.5" / filename)
        matches[filename] = bool(reproduced is not None and expected and expected == actual)
    legacy_error = None
    try:
        legacy = legacy_checks()
    except Exception:
        legacy = {}
        legacy_error = traceback.format_exc()
        log.write("\nEarlier source comparison failed:\n" + legacy_error)
    prior_archive_matches = sha(ROOT / "history/anticipatory-agents-v0.4.zip") == plan["prior_release_sha256"]
    provenance = read_json(ROOT / "data/energy/provenance.json")
    trace_hash = sha(ROOT / "data/energy/trace.csv")
    trace_matches = bool(trace_hash and trace_hash == plan["trace_sha256"] == provenance["trace_sha256"])
    source_excerpt_matches = sha(ROOT / "data/energy/source_t1.tsf") == provenance["source_excerpt_sha256"]
    metrics = read_json(ROOT / "verification-v0.5/summary.json") if reproduced is not None else None
    pilot_matches = bool(metrics and len(plan["sessions"]) == 6
                         and metrics["live_episodes"] == len(plan["sessions"])
                         and metrics["arms"]["mae"]["episodes"] == 3
                         and metrics["arms"]["decision"]["episodes"] == 3
                         and metrics["unique_prospective_hours"] == 168
                         and metrics["all_replays_matched"])
    test_count_matches = outcome.testsRun == EXPECTED_TEST_COUNT
    passed = (outcome.wasSuccessful() and test_count_matches
              and len(frozen) == 12 and all(frozen.values())
              and bool(assignments) and all(all(checks.values()) for checks in assignments.values())
              and bool(complete) and all(complete.values()) and all(matches.values())
              and bool(legacy) and all(legacy.values()) and trace_matches
              and source_excerpt_matches and prior_archive_matches and pilot_matches)
    validation = {
        "release": "0.5.0",
        "passed": passed,
        "tests": {"run": outcome.testsRun, "failures": len(outcome.failures),
                  "errors": len(outcome.errors), "skipped": len(outcome.skipped),
                  "expected_count": EXPECTED_TEST_COUNT, "count_matches": test_count_matches},
        "legacy_v04_source_and_test_files_unchanged": legacy,
        "legacy_comparison_error": legacy_error,
        "prior_v04_archive_matches_frozen_hash": prior_archive_matches,
        "frozen_causal_source_and_protocol_matches": frozen,
        "frozen_controller_assignment_and_launcher_matches": assignments,
        "all_frozen_live_sessions_completed": complete,
        "six_completed_episodes_and_exact_replays": pilot_matches,
        "output_files_reproduce_byte_for_byte": matches,
        "trace_matches_frozen_plan_and_provenance": trace_matches,
        "source_excerpt_matches_provenance": source_excerpt_matches,
        "actual_trace_sha256": trace_hash,
        "live_pilot": metrics,
        "reproduction_error": reproduction_error,
        "live_provider": "Six fresh ChatGPT controller contexts, three per evidence mode, through a public file bridge",
        "fresh_llm_inference_repeated_by_validation": False,
        "optional_responses_api_adapter_tested": "offline mocked HTTP only",
        "agent_improvement_or_belief_correctness_required_for_release_pass": False,
        "subjective_consciousness_assessed": False,
        "interface_is_hardened_security_sandbox": False,
    }
    write_json(ROOT / "VALIDATION.json", validation)
    (ROOT / "VALIDATION.txt").write_text(log.getvalue(), encoding="utf-8")
    print(json.dumps(validation, indent=2, sort_keys=True))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
