"""Prospectively frozen v0.18 cohorts on the unchanged native file bridge."""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import secrets

from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.serialization import read_json, write_json
from studies.navigation_v016 import view as resource_view

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ("ladder", "ablation", "declarations", "cue")
MAX_SUBMISSIONS = 180
PRIOR_FREEZES = (
    "experiments/navigation_v017_ablation_freeze.json",
    "experiments/navigation_v017_delayed_stakes_freeze.json",
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def paths(study):
    if study not in STUDIES:
        raise ValueError("unknown v0.18 study")
    return (ROOT / f"experiments/navigation_v018_{study}_spec.json",
            ROOT / f"experiments/navigation_v018_{study}_freeze.json",
            ROOT / "runs/v018" / study)


def register(domain):
    if domain == "navigation-resource":
        from anticipatory_agents.navigation_resource_registration import register as implementation
    elif domain == "navigation-frontier":
        from anticipatory_agents.navigation_frontier_registration import register as implementation
    elif domain == "navigation-plain":
        from anticipatory_agents.navigation_plain_registration import register as implementation
    elif domain == "navigation-declarations":
        from anticipatory_agents.navigation_declarations_registration import register as implementation
    else:
        raise ValueError("unsupported v0.18 domain")
    implementation()


def verify(study):
    _, freeze_path, _ = paths(study)
    record = read_json(freeze_path)
    mismatches = [name for name, expected in record["files"].items()
                  if not (ROOT / name).is_file() or sha(ROOT / name) != expected]
    return {"matched": not mismatches, "mismatches": mismatches,
            "freeze_sha256": sha(freeze_path), "study": study}


def require_freeze(study):
    result = verify(study)
    if not result["matched"]:
        raise ValueError("frozen source changed: " + ", ".join(result["mismatches"]))
    return result


def freeze(study):
    spec_path, freeze_path, run_root = paths(study)
    if freeze_path.exists() or (run_root / "study.json").exists():
        raise ValueError("population already frozen or initialized")
    spec = read_json(spec_path)
    if spec["study"] != study or not spec["population"]:
        raise ValueError("invalid population specification")
    names = set(PRIOR_FREEZES)
    for prior in PRIOR_FREEZES:
        record = read_json(ROOT / prior)
        for name, expected in record["files"].items():
            if sha(ROOT / name) != expected:
                raise ValueError("prior frozen source was modified: " + name)
            names.add(name)
    names.update(spec["frozen_files"])
    names.update((str(spec_path.relative_to(ROOT)), "studies/navigation_v018.py"))
    write_json(freeze_path, {
        "study": "navigation-v0.18-" + study,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "files": {name: sha(ROOT / name) for name in sorted(names)},
        "population_size": len(spec["population"]),
        "specification": str(spec_path.relative_to(ROOT)),
        "scope": "Prospective protocol; retain all assignments and attempts, without adverse-outcome replacement.",
    })
    return verify(study)


def initialize(study):
    frozen = require_freeze(study)
    spec_path, _, run_root = paths(study)
    if (run_root / "study.json").exists():
        raise ValueError("population already initialized")
    spec = read_json(spec_path)
    rows = []
    for declared in spec["population"]:
        # The actor's path does not disclose the treatment or scoring cohort.
        session = ROOT / "runs/v018" / ("session-" + secrets.token_hex(5))
        config = declared["config"]
        register(config["domain"])
        bridge.start(session, config=config, provider="fresh_live_llm_context")
        instruction_path = ROOT / declared.get("instructions", spec["instructions"])
        (session / "public/CONTROLLER.txt").write_bytes(instruction_path.read_bytes())
        factors = {key: copy.deepcopy(value) for key,value in declared.items()
                   if key not in ("config", "instructions")}
        metadata = {**factors, "study": study, "condition": declared["condition"], "replicate": declared["replicate"],
                    "source_freeze_sha256": frozen["freeze_sha256"],
                    "controller_source": str(instruction_path.relative_to(ROOT)),
                    "controller_instructions_sha256": sha(instruction_path),
                    "cooperative_access_boundary": True, "fresh_context_required": True}
        write_json(session / "private/study_metadata.json", metadata)
        rows.append({**factors, "session": str(session.relative_to(ROOT))})
    manifest = {"study": study, "sessions": rows, "fresh_live_contexts": len(rows),
                "source_freeze_sha256": frozen["freeze_sha256"],
                "initialized_utc": datetime.now(timezone.utc).isoformat(),
                "scope": "Independent fresh conversational contexts under a cooperative public-only access contract."}
    write_json(run_root / "study.json", manifest)
    return manifest


def session_identity(session):
    session = Path(session)
    metadata = read_json(session / "private/study_metadata.json")
    frozen = require_freeze(metadata["study"])
    if metadata["source_freeze_sha256"] != frozen["freeze_sha256"]:
        raise ValueError("session study identity mismatch")
    source = ROOT / metadata["controller_source"]
    if (sha(session / "public/CONTROLLER.txt") != metadata["controller_instructions_sha256"]
            or sha(source) != metadata["controller_instructions_sha256"]):
        raise ValueError("controller instructions changed")
    register(read_json(session / "private/config.json")["domain"])
    return metadata, frozen


def step(session, decision):
    session_identity(session)
    if len(list((Path(session) / "transcript").glob("attempt-*"))) >= MAX_SUBMISSIONS:
        raise ValueError("submission limit reached; retain incomplete episode")
    return bridge.step(session, decision, provider="fresh_live_llm_context")


def view(session):
    p = read_json(Path(session) / "public/request.json")
    if "owned_map_model" not in p or "installed_route" not in p:
        return p
    result = resource_view(session)
    for key in ("phase", "frontier_contract", "frontier_record", "focal_landmark",
                "long_leg_origin", "station_markers", "public_depot_catalog",
                "required_forecast_targets", "frontier", "frontier_event",
                "forecast_targets", "locked_forecast", "pre_disclosure_forecast",
                "stakes_revealed", "markers", "public_depots", "receipt_history",
                "risk_contract", "scoring", "probability_contract", "disclosure"):
        if key in p:
            result[key] = p[key]
    return result


def replay(session):
    metadata, frozen = session_identity(session)
    result = bridge.replay(session)
    result.update(source_freeze=frozen, controller_instructions_match=True,
                  study_identity_matches=True, study=metadata["study"])
    result["matched"] = result["matched"] and frozen["matched"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for name in ("freeze", "verify", "initialize"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--study", choices=STUDIES, required=True)
    for name in ("step", "view", "replay"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--session", type=Path, required=True)
        if name == "step":
            cmd.add_argument("--decision", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "freeze": result = freeze(args.study)
    elif args.mode == "verify": result = verify(args.study)
    elif args.mode == "initialize": result = initialize(args.study)
    elif args.mode == "step": result = step(args.session, args.decision)
    elif args.mode == "view": result = view(args.session)
    else: result = replay(args.session)
    import json
    print(json.dumps(result, indent=2, allow_nan=False))
    if args.mode in ("verify", "replay") and not result["matched"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
