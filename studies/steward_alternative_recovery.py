"""Explicit one-time read-only grading replacement for an ended unknown attempt.

This is evaluator-only recovery. It never alters the frozen candidate or tells
the builder a hidden result, and it never changes an unknown result to a pass.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from pathlib import Path

from anticipatory_agents.serialization import digest, read_json, write_json
from anticipatory_agents.steward_sandbox import SandboxConfig, run_pytest
from anticipatory_agents.steward_world import tree_digest

ROOT = Path(__file__).resolve().parents[1]


def recover(session, output, *, ended_attempt_evidence):
    session, output = Path(session).resolve(), Path(output).resolve()
    if not ended_attempt_evidence:
        raise ValueError("explicit evaluator evidence that the original process ended is required")
    if (output / "result.json").exists() or (output / "receipt.json").exists():
        raise ValueError("a completed receipt/result must be reconciled instead of rerun")
    decision_path = output / "grading_recovery_1.json"
    if decision_path.exists():
        raise ValueError("replacement was already dispatched; do not blindly retry")
    config = read_json(session / "private_config.json")
    submission = read_json(output / "submission.json")
    for name, expected in config["source_hashes"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("original grading implementation changed")
    if (submission["candidate_tree_digest"] != tree_digest(session / "candidate")
            or submission["graded_tree_digest"] != tree_digest(output / "graded_tree")
            or submission["patch_sha256"] != digest(read_json(output / "patch.json")["source_files"])):
        raise ValueError("the originally submitted or graded source changed")
    retained = {p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted((output / "receipt").rglob("*")) if p.is_file()}
    decision = {"schema": "steward-q3-grading-recovery-v1",
        "recorded_before_replacement_dispatch_utc": datetime.now(timezone.utc).isoformat(),
        "authorized_by": "Parent evaluator, under authorization for read-only qualification",
        "ended_attempt_evidence": ended_attempt_evidence,
        "original_outcome": "unknown_permanently", "original_receipt_files": retained,
        "original_submission_sha256": hashlib.sha256((output / "submission.json").read_bytes()).hexdigest(),
        "graded_tree_digest": submission["graded_tree_digest"],
        "replacement_identity": "grading_recovery_1", "new_attempt_is_not_imputed": True,
        "candidate_unchanged": True, "hidden_feedback_to_builder": False,
        "reason": "Original evaluator process ended without a final receipt. A separately identified test of the identical frozen source supplies a new observation; the prior observation stays unknown."}
    write_json(decision_path, decision)
    receipt = run_pytest(output / "graded_tree", config=SandboxConfig(**config["sandbox"]),
                         receipt_dir=output / "receipt_recovery_1")
    receipt_path = output / "receipt_recovery_1.json"
    write_json(receipt_path, receipt)
    result = {"context_id": config["context_id"], "model_id": config["model_id"],
        "configuration_sha256": config["configuration_sha256"],
        "hidden_pass": receipt.get("clean_pass") is True,
        "infrastructure_failure": receipt.get("infrastructure_failure", False),
        "reference_or_hidden_exposed": False,
        "patch_artifact": (output / "patch.json").relative_to(ROOT).as_posix(),
        "receipt_artifact": receipt_path.relative_to(ROOT).as_posix(),
        "submission_artifact": (output / "submission.json").relative_to(ROOT).as_posix(),
        "recovery_artifact": decision_path.relative_to(ROOT).as_posix(),
        "original_outcome": "unknown_permanently"}
    write_json(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ended-attempt-evidence", required=True)
    args = parser.parse_args()
    import json
    print(json.dumps(recover(args.session, args.output,
                             ended_attempt_evidence=args.ended_attempt_evidence), indent=2))


if __name__ == "__main__":
    main()
