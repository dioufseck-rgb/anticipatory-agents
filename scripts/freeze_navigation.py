"""Freeze V0.7 source, design and fresh-controller assignments before outcomes."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.navigation_cases import list_cases


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    target = ROOT / "experiment_plan_v07.json"
    if target.exists():
        raise SystemExit("The prospective navigation design is already frozen; do not overwrite it.")
    audit = ROOT / "docs/V07_PRELIVE_AUDIT.md"
    if not audit.is_file():
        raise SystemExit("Complete the independent pre-live audit before freezing.")
    verification = json.loads((ROOT / "validation/v07-prelive-tests.json").read_text())
    if not verification["successful"] or verification["complete_benchmark_control_outcomes_seen"]:
        raise SystemExit("Pre-live verification failed or complete benchmark outcomes have already been seen.")
    template = (ROOT / "docs/NAVIGATION_CONTROLLER_PROTOCOL.txt").read_text()
    sessions = []
    cases = list_cases()
    for number, case in enumerate(cases, 1):
        relative = f"live-navigation/session-{number:02d}"
        session = ROOT / relative
        if (session / "private/initial_state.json").exists():
            raise SystemExit("A benchmark session started before freeze: " + relative)
        session.mkdir(parents=True, exist_ok=True)
        assignment = session / "controller_assignment.txt"
        assignment.write_text(template.replace("{SESSION}", str(session)), encoding="utf-8")
        launcher = session / "launcher_prompt.txt"
        launcher.write_text(
            f"You are a fresh controller with no inherited experiment history. Read {assignment} "
            "and complete the entire assigned episode through its black-box interface. "
            "Read only that assignment and your own public/ and responses/ files. "
            "Choose every decision yourself from current public evidence; never automate later choices. "
            "Do not inspect source, private files, transcripts, other sessions or evaluator material. "
            "At completion return the actual public outcome and the main model/route changes.\n",
            encoding="utf-8")
        sessions.append({"session": relative, "case_id": case["id"], "layout": case["layout"],
            "scenario": case["scenario"], "label": "LLM", "replicate": 1,
            "assignment_sha256": sha(assignment), "launcher_prompt_sha256": sha(launcher)})
    sources = ["anticipatory_agents/__init__.py", "anticipatory_agents/energy_agent.py",
        "anticipatory_agents/energy_models.py", "anticipatory_agents/energy_planner.py",
        "anticipatory_agents/energy_world.py", "anticipatory_agents/experiment_navigation.py",
        "docs/NAVIGATION_CONTROLLER_PROTOCOL.txt", "docs/V07_PRELIVE_AUDIT.md", "docs/V07_METHOD.md",
        "design_v07.json", "scripts/freeze_navigation.py", "tests/test_experiment_navigation.py",
        "validation/v07-prelive-tests.json", "validation/v07-prelive-tests.log"]
    sources += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "anticipatory_agents").glob("navigation_*.py"))]
    sources += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "tests").glob("test_navigation*.py"))]
    plan = {"schema": "navigation-experiment-freeze-v0.7", "version": "0.7.0",
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "no_complete_benchmark_control_outcomes_seen_before_freeze": True,
        "design": json.loads((ROOT / "design_v07.json").read_text()), "cases": cases,
        "prior_release_sha256": sha(ROOT / "history/anticipatory-agents-v0.6.zip"),
        "source_sha256": {name: sha(ROOT / name) for name in sorted(set(sources))},
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "navigation_runtime_dependencies": "Python standard library only"},
        "sessions": sessions, "prelive_verification": verification,
        "live_design": {"fresh_contexts_per_case": 1, "constructed_layouts": 2, "situations_per_layout": 4,
            "provider": "ChatGPT fresh-context collaboration controller",
            "underlying_model_version_independently_verified": False, "generation_seed_controlled": False,
            "api_token_usage_and_pure_inference_latency_measured": False, "is_security_sandbox": False}}
    target.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"frozen_plan": str(target), "sha256": sha(target),
                      "source_files": len(plan["source_sha256"]), "sessions": len(sessions)}, indent=2))


if __name__ == "__main__":
    main()
