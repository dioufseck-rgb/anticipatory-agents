"""v0.20 two-model fork cohort and native file-bridge interface.

The study is not frozen until source-bound preflight, baseline, test and
independent-review gates pass. Initialization and every live submission require
the exact frozen source; all assigned contexts and attempts are retained.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets

from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.serialization import read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "experiments/navigation_v020_twomodel_spec.json"
FREEZE = ROOT / "experiments/navigation_v020_twomodel_freeze.json"
RUN_ROOT = ROOT / "runs/v020"
MAX_SUBMISSIONS = 100
PRIOR_FREEZES = ("experiments/navigation_v019_fork_freeze.json",)
PREFLIGHT = "results/v020/preflight.json"
BASELINES = "results/v020/baseline_preflight.json"
REVIEW = "docs/V020_DESIGN_REVIEW.md"
VALIDATION = "validation/v020-prelive.json"
TEST_LOG = "validation/v020-prelive-tests.log"
LIVE_PREDICTIONS = "experiments/navigation_v020_live_predictions.json"
REQUIRED_FROZEN_FILES = {
    PREFLIGHT, BASELINES, REVIEW, VALIDATION, TEST_LOG, LIVE_PREDICTIONS,
    "studies/navigation_v020.py", "studies/navigation_v020_evaluation.py",
    "scripts/preflight_navigation_v020.py", "scripts/report_navigation_v020.py",
    "scripts/manage_navigation_v020_contexts.py",
    "tests/test_navigation_v020.py", "tests/test_navigation_v020_bridge.py",
    "tests/test_navigation_v020_evaluation.py", "tests/test_navigation_v020_preflight.py",
    "tests/test_navigation_v020_lifecycle.py",
    "docs/V020_TWOMODEL_PROTOCOL.md", "docs/V020_TWOMODEL_CONTROLLER.txt",
    "docs/V020_TWOMODEL_ACTOR_LAUNCH.txt",
    "experiments/navigation_v020_baseline_predictions.json",
    "anticipatory_agents/navigation_twomodel_agent.py",
    "anticipatory_agents/navigation_twomodel_cases.py",
    "anticipatory_agents/navigation_twomodel_registration.py",
    "studies/navigation_v020_baselines.py",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def register():
    from anticipatory_agents.navigation_twomodel_registration import register as implementation
    implementation()


def verify():
    if not FREEZE.is_file():
        return {"matched": False, "mismatches": ["study is not frozen: " + str(FREEZE.relative_to(ROOT)) + " is absent"],
                "freeze_sha256": None, "study": "twomodel"}
    record = read_json(FREEZE)
    mismatches = [name for name, expected in record["files"].items()
                  if not (ROOT/name).is_file() or sha(ROOT/name) != expected]
    return {"matched": not mismatches, "mismatches": mismatches,
            "freeze_sha256": sha(FREEZE), "study": "twomodel"}


def require_freeze():
    result = verify()
    if not result["matched"]:
        raise ValueError("frozen source changed: " + ", ".join(result["mismatches"]))
    return result


def validation_sources(spec):
    """Inputs bound to the final pre-live test run, excluding its own output."""
    excluded = {REVIEW, VALIDATION, TEST_LOG}
    return sorted((set(spec["frozen_files"]) - excluded) | {str(SPEC.relative_to(ROOT))})


def _check_source_hashes(record, label, required=()):
    hashes = record.get("source_sha256")
    if not isinstance(hashes, dict) or not hashes:
        raise ValueError(label + " has no source hashes")
    if not set(required).issubset(hashes):
        raise ValueError(label + " does not cover required source inputs")
    for name, expected in hashes.items():
        path = ROOT / name
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError(label + " contains an invalid source path")
        if not path.is_file() or sha(path) != expected:
            raise ValueError(label + " source changed: " + name)


def prelive_gates(spec):
    """Fail closed on missing, failed or stale scientific readiness evidence."""
    missing = REQUIRED_FROZEN_FILES - set(spec.get("frozen_files", []))
    if missing:
        raise ValueError("required gate files omitted from freeze: " + ", ".join(sorted(missing)))
    for name in REQUIRED_FROZEN_FILES:
        if not (ROOT / name).is_file():
            raise ValueError("missing pre-live artifact: " + name)
    preflight = read_json(ROOT / PREFLIGHT)
    if preflight.get("passed") is not True:
        raise ValueError("public-surface preflight has not passed")
    _check_source_hashes(preflight, "public-surface preflight", (
        "scripts/preflight_navigation_v020.py",
        "anticipatory_agents/navigation_twomodel_agent.py",
        "anticipatory_agents/navigation_twomodel_cases.py"))
    baselines = read_json(ROOT / BASELINES)
    predictions = ROOT / "experiments/navigation_v020_baseline_predictions.json"
    if (baselines.get("all_predictions_matched") is not True
            or baselines.get("mismatches") != []
            or baselines.get("worlds") != 14
            or len(baselines.get("rows", [])) != 98
            or not all(row.get("matches_prediction") is True for row in baselines["rows"])
            or baselines.get("predictions_sha256") != sha(predictions)):
        raise ValueError("baseline preflight is missing or inconsistent with prospective predictions")
    validation = read_json(ROOT / VALIDATION)
    if (validation.get("passed") is not True or validation.get("exit_code") != 0
            or validation.get("tests_run", 0) < 422
            or validation.get("test_log_sha256") != sha(ROOT / TEST_LOG)):
        raise ValueError("complete navigation test gate has not passed")
    _check_source_hashes(validation, "pre-live test validation", validation_sources(spec))
    if "Review-Status: APPROVED" not in (ROOT / REVIEW).read_text().splitlines():
        raise ValueError("independent design review has not approved the pre-live artifacts")
    live_predictions = read_json(ROOT / LIVE_PREDICTIONS)
    if (live_predictions.get("declared_before_live") is not True
            or live_predictions.get("population_size") != 28):
        raise ValueError("live predictions must be declared prospectively for all 28 contexts")
    return {"public_surface": True, "baseline_predictions": True,
            "navigation_tests": True, "independent_review": True,
            "prospective_live_predictions": True}


def freeze():
    if FREEZE.exists() or (RUN_ROOT/"study.json").exists():
        raise ValueError("population already frozen or initialized")
    spec = read_json(SPEC)
    if spec["study"] != "twomodel" or len(spec["population"]) != 28:
        raise ValueError("invalid two-model population")
    identities = [(row["condition"], row["replicate"]) for row in spec["population"]]
    if len(set(identities)) != 28 or len({row["condition"] for row in spec["population"]}) != 14:
        raise ValueError("population must contain two distinct contexts for each of fourteen worlds")
    for condition in {row["condition"] for row in spec["population"]}:
        if sorted(rep for name, rep in identities if name == condition) != [1, 2]:
            raise ValueError("each world must retain its two declared replicates")
    gates = prelive_gates(spec)
    names = set(PRIOR_FREEZES)
    for prior in PRIOR_FREEZES:
        for name, expected in read_json(ROOT/prior)["files"].items():
            if sha(ROOT/name) != expected:
                raise ValueError("prior frozen source was modified: " + name)
            names.add(name)
    names.update(spec["frozen_files"])
    names.update((str(SPEC.relative_to(ROOT)), "studies/navigation_v020.py"))
    write_json(FREEZE, {
        "study": "navigation-v0.20-twomodel", "created_utc": datetime.now(timezone.utc).isoformat(),
        "files": {name: sha(ROOT/name) for name in sorted(names)},
        "population_size": 28, "engineered_worlds": 14,
        "specification": str(SPEC.relative_to(ROOT)),
        "prelive_gates": gates,
        "scope": "Prospective source, protocol, measures and predictions. Retain every assigned context and response attempt.",
    })
    return verify()


def initialize():
    frozen = require_freeze()
    if RUN_ROOT.exists() and any(RUN_ROOT.iterdir()):
        raise ValueError("run directory is nonempty; retain any existing initialization attempts")
    spec = read_json(SPEC)
    register()
    rows = []
    for declared in spec["population"]:
        session = RUN_ROOT/("session-"+secrets.token_hex(5))
        bridge.start(session, config=declared["config"], provider="fresh_live_llm_context")
        instruction = ROOT/spec["instructions"]
        (session/"public/CONTROLLER.txt").write_bytes(instruction.read_bytes())
        factors = {k:copy.deepcopy(v) for k,v in declared.items() if k!="config"}
        metadata = {**factors, "study":"twomodel", "source_freeze_sha256":frozen["freeze_sha256"],
                    "controller_source":str(instruction.relative_to(ROOT)),
                    "controller_instructions_sha256":sha(instruction),
                    "cooperative_access_boundary":True, "fresh_context_required":True,
                    "history_acquisition":"scripted native commands, not live controller decisions"}
        write_json(session/"private/study_metadata.json",metadata)
        rows.append({**factors,"session":str(session.relative_to(ROOT))})
    result={"study":"twomodel","sessions":rows,"fresh_live_contexts":28,"engineered_worlds":14,
            "source_freeze_sha256":frozen["freeze_sha256"],
            "initialized_utc":datetime.now(timezone.utc).isoformat(),
            "scope":"Fresh conversational contexts under a cooperative public-only contract; no operating-system isolation claim."}
    write_json(RUN_ROOT/"study.json",result)
    return result


def session_identity(session):
    session=Path(session)
    metadata=read_json(session/"private/study_metadata.json")
    frozen=require_freeze()
    if metadata["study"]!="twomodel" or metadata["source_freeze_sha256"]!=frozen["freeze_sha256"]:
        raise ValueError("session study identity mismatch")
    source=ROOT/metadata["controller_source"]
    if sha(source)!=metadata["controller_instructions_sha256"] or sha(session/"public/CONTROLLER.txt")!=sha(source):
        raise ValueError("controller instructions changed")
    register()
    return metadata,frozen


def step(session,decision):
    session_identity(session)
    if len(list((Path(session)/"transcript").glob("attempt-*")))>=MAX_SUBMISSIONS:
        raise ValueError("submission limit reached; retain incomplete episode")
    return bridge.step(session,decision,provider="fresh_live_llm_context")


def view(session):
    # The full public packet is intentional: no analyst-selected evidence counts
    # or case labels are added to the controller's information.
    return read_json(Path(session)/"public/request.json")


def replay(session):
    metadata,frozen=session_identity(session)
    result=bridge.replay(session)
    result.update(source_freeze=frozen,controller_instructions_match=True,
                  study_identity_matches=True,study=metadata["study"])
    result["matched"]=result["matched"] and frozen["matched"]
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="mode",required=True)
    for name in ("freeze","verify","initialize"):
        subs.add_parser(name)
    for name in ("step","view","replay"):
        p=subs.add_parser(name);p.add_argument("--session",type=Path,required=True)
        if name=="step":p.add_argument("--decision",type=Path,required=True)
    args=parser.parse_args()
    if args.mode=="freeze":r=freeze()
    elif args.mode=="verify":r=verify()
    elif args.mode=="initialize":r=initialize()
    elif args.mode=="step":r=step(args.session,args.decision)
    elif args.mode=="view":r=view(args.session)
    else:r=replay(args.session)
    print(json.dumps(r,indent=2,allow_nan=False))
    if args.mode in ("verify","replay") and not r["matched"]:raise SystemExit(1)


if __name__=="__main__":main()
