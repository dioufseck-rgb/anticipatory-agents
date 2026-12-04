"""Separate, immutable v0.16 protocols on the unchanged common file bridge.

Each population has its own specification and source freeze. Controller-facing
view reads only its public packet. No action selection is performed here.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import secrets

from anticipatory_agents import bridge
from anticipatory_agents.serialization import read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
MAX_SUBMISSIONS = 140
STUDIES = ("gap9", "stakes", "ablation")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def paths(study):
    if study not in STUDIES:
        raise ValueError("unknown v0.16 study")
    return (ROOT / f"experiments/navigation_v016_{study}_spec.json",
            ROOT / f"experiments/navigation_v016_{study}_freeze.json",
            ROOT / "runs/v016" / study)


def register(domain):
    if domain == "navigation-resource":
        from anticipatory_agents.navigation_resource_registration import register as implementation
    elif domain == "navigation-stakes":
        from anticipatory_agents.navigation_stakes_registration import register as implementation
    else:
        raise ValueError("unsupported v0.16 domain")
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
    old = read_json(ROOT / "experiments/navigation_v015_freeze.json")
    for name, expected in old["files"].items():
        if sha(ROOT / name) != expected:
            raise ValueError("v0.15 source was modified: " + name)
    names = sorted(set(old["files"]) | set(spec["frozen_files"]) |
                   {str(spec_path.relative_to(ROOT)), "studies/navigation_v016.py"})
    write_json(freeze_path, {
        "study": "navigation-v0.16-" + study,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "files": {name: sha(ROOT / name) for name in names},
        "population_size": len(spec["population"]),
        "specification": str(spec_path.relative_to(ROOT)),
        "scope": "Prospective protocol; all registered episodes retained, no replacement of adverse outcomes.",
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
        session = run_root / ("session-" + secrets.token_hex(5))
        config = declared["config"]
        register(config["domain"])
        bridge.start(session, config=config, provider="fresh_live_llm_context")
        instruction_path = ROOT / declared.get("instructions", spec["instructions"])
        (session / "public/CONTROLLER.txt").write_bytes(instruction_path.read_bytes())
        metadata = {"study": study, "condition": declared["condition"],
                    "replicate": declared["replicate"],
                    "source_freeze_sha256": frozen["freeze_sha256"],
                    "controller_source": str(instruction_path.relative_to(ROOT)),
                    "controller_instructions_sha256": sha(instruction_path),
                    "cooperative_access_boundary": True, "fresh_context_required": True}
        write_json(session / "private/study_metadata.json", metadata)
        rows.append({"condition": declared["condition"], "replicate": declared["replicate"],
                     "session": str(session.relative_to(ROOT))})
    manifest = {"study": study, "sessions": rows, "fresh_live_contexts": len(rows),
                "source_freeze_sha256": frozen["freeze_sha256"],
                "initialized_utc": datetime.now(timezone.utc).isoformat(),
                "scope": "Fresh cooperative contexts; descriptive small-cell study, not an independent population reliability estimate."}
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
    config = read_json(session / "private/config.json")
    register(config["domain"])
    return metadata, frozen


def step(session, decision):
    session_identity(session)
    if len(list((Path(session) / "transcript").glob("attempt-*"))) >= MAX_SUBMISSIONS:
        raise ValueError("submission limit reached; retain unfinished episode")
    return bridge.step(session, decision, provider="fresh_live_llm_context")


def view(session):
    p = read_json(Path(session) / "public/request.json")
    m, route = p["owned_map_model"], p["installed_route"]
    keys = ("done", "tick", "position", "goal", "energy", "capacity", "decision_fee",
            "batch_limit", "sensor_radius", "ticks_remaining", "cycles_remaining",
            "decision_index", "status", "scoring", "risk_contract", "recovery")
    return {**{key: p[key] for key in keys if key in p},
            "packet_id": p.get("packet_id"), "map_model_id": m["id"], "grid": m["grid"],
            "landmarks": m["landmarks"],
            "observed_food": {key: value for key, value in m["observed"].items() if value["food"]},
            "map_counts": p["map_views"]["counts"], "route_validity": p["route_validity"],
            "self_cost_model": p["owned_execution_model"],
            "route": {key: route.get(key) for key in
                      ("id", "target", "mode", "cost_basis", "reachable", "route_cursor",
                       "remaining_commands", "required_food", "energy_trace", "preparation")},
            "patterns": m["patterns"], "projections": m["projections"],
            "projection_audit": p["projection_audit"], "pending_observations": p["pending_observations"],
            "budgets": p["budgets"], "summary": p.get("summary")}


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
