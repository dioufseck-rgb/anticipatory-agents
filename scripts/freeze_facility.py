"""Record the V0.6 design and controller assignments before prospective runs."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy
import scipy


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    target = ROOT / "experiment_plan_v06.json"
    if target.exists():
        raise SystemExit("The prospective design is already frozen; do not overwrite it.")
    audit = ROOT / "docs/V06_PRELIVE_AUDIT.md"
    if not audit.is_file():
        raise SystemExit("Complete the independent pre-live audit before freezing.")
    verification = json.loads((ROOT / "validation/v06-prelive-tests.json").read_text())
    if not verification["successful"] or verification["new_real_period_control_outcomes_seen"]:
        raise SystemExit("Pre-live verification is unsuccessful or prospective outcomes have already been seen.")
    template = (ROOT / "docs/FACILITY_CONTROLLER_PROTOCOL.txt").read_text()
    sessions = []
    order = (("clean", 1), ("demand", 1), ("delay", 1),
             ("delay", 2), ("clean", 2), ("demand", 2))
    for number, (scenario, replicate) in enumerate(order, 1):
        relative = f"live-facility/session-{number:02d}"
        session = ROOT / relative
        session.mkdir(parents=True, exist_ok=True)
        assignment = session / "controller_assignment.txt"
        assignment.write_text(template.replace("{SESSION}", str(session)), encoding="utf-8")
        launcher = session / "launcher_prompt.txt"
        launcher.write_text(
            f"You are a fresh controller with no inherited experiment history. Read {assignment} "
            "and complete the entire assigned episode through its black-box interface. "
            "Read only that assignment and your own public/ and responses/ files. "
            "Choose every decision yourself from current public evidence; never automate later choices. "
            "Do not inspect source, private files, other sessions, or evaluator material. "
            "At completion return the actual public outcome and the main model/plan changes.\n",
            encoding="utf-8")
        sessions.append({"session": relative, "scenario": scenario, "replicate": replicate,
                         "label": f"LLM {replicate}", "assignment_sha256": sha(assignment),
                         "launcher_prompt_sha256": sha(launcher)})
    sources = ["anticipatory_agents/__init__.py", "anticipatory_agents/energy_agent.py",
               "anticipatory_agents/energy_models.py", "anticipatory_agents/energy_planner.py",
               "anticipatory_agents/energy_world.py", "anticipatory_agents/experiment_facility.py",
               "docs/FACILITY_CONTROLLER_PROTOCOL.txt", "docs/V06_PRELIVE_AUDIT.md", "docs/V06_METHOD.md",
               "design_v06.json", "requirements-facility.txt", "scripts/freeze_facility.py",
               "validation/v06-prelive-tests.json", "validation/v06-prelive-tests.log",
               "scripts/prepare_facility_data.py"]
    sources += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "anticipatory_agents").glob("facility_*.py"))]
    sources += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "tests").glob("test_facility*.py"))]
    sources.append("tests/test_experiment_facility.py")
    plan = {"schema": "facility-experiment-freeze-v0.6", "version": "0.6.0",
            "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
            "no_new_period_control_outcomes_seen_before_freeze": True,
            "design": json.loads((ROOT / "design_v06.json").read_text()),
            "prospective_window": [1008, 1032], "elapsed_history_at_start": [0, 1008],
            "trace_sha256": sha(ROOT / "data/facility/trace.csv"),
            "source_excerpt_sha256": sha(ROOT / "data/energy/source_t1.tsf"),
            "prior_release_sha256": sha(ROOT / "history/anticipatory-agents-v0.5.zip"),
            "source_sha256": {name: sha(ROOT / name) for name in sorted(set(sources))},
            "environment": {"python": platform.python_version(), "numpy": numpy.__version__,
                            "scipy": scipy.__version__, "platform": platform.platform()},
            "sessions": sessions,
            "live_design": {"fresh_contexts_per_scenario": 2, "scenarios": 3,
                            "independent_exogenous_days": 1, "hours_per_episode": 24,
                            "provider": "ChatGPT fresh-context collaboration controller",
                            "underlying_model_version_independently_verified": False,
                            "generation_seed_controlled": False,
                            "api_token_usage_and_pure_inference_latency_measured": False,
                            "is_security_sandbox": False},
            "baseline_design": {
                "ordinary": ["fixed_model_4h", "fixed_model_hourly", "receipt_residual_rule"],
                "references": ["current_execution_state_reference", "hindsight_physical_relaxation"],
                "rule": "Last four actual-minus-causal-mean7 residuals, hourly replanning; charged receipt inspections at 0, 8, 16.",
                "limits": "Controls permit 32 plan installations and 64 model revisions, versus 8/8 for live controllers. These are not compute-matched comparisons.",
                "hindsight_scope": "Future background and all job releases, zero execution delay; optimistic physical relaxation, not causal and not an exact delayed-system optimum."},
            "local_counterfactuals": {
                "selection": "Every replan whose active model identities differ from the currently installed plan dependencies.",
                "branches": ["actual_replan", "retain_installed_plan", "replan_with_prior_models"],
                "interval": "Immediately before that replan until the next recorded replan, or episode end.",
                "controls": "Same current physical state, accepted queue, public evidence and future physical inputs. Prior-model branch still has inspected pending records.",
                "limit": "Fixed-interval plan effects only; later LLM decisions are not regenerated. Inspected pending evidence and FIFO may induce the same effective delay even with the old delay declaration."},
            "figure_episode_selection": "First registered LLM replicate in each scenario, irrespective of outcome.",
            "primary_ranking": "Lexicographic service vector then adjusted energy cost; comparisons use absolute tolerance 1e-6.",
            "prelive_verification": verification,
            "data_provenance": json.loads((ROOT / "data/facility/provenance.json").read_text())}
    target.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"frozen_plan": str(target), "sha256": sha(target),
                      "source_files": len(plan["source_sha256"]), "sessions": len(sessions),
                      "prospective_window": plan["prospective_window"]}, indent=2))


if __name__ == "__main__":
    main()
