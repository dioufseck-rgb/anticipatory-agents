"""Public-test transport for independent Q3 alternative-solution builders.

Builders may edit only their exported candidate tree. Hidden grading is an
evaluator function and is never returned by the public-test CLI.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re

from anticipatory_agents.serialization import digest, read_json, write_json
from anticipatory_agents.steward_sandbox import SandboxConfig, run_pytest
from anticipatory_agents.steward_world import (
    RepositoryWorld, copy_tree, export_commit, make_grading_tree, tree_digest,
)

ROOT = Path(__file__).resolve().parents[1]


def initialize(session, repo, task, sandbox, *, context_id, model_id, configuration_sha256):
    session = Path(session).resolve()
    if session.exists():
        raise ValueError("alternative context directory already exists")
    session.mkdir(parents=True)
    export_commit(repo, task["canonical_base"], session / "canonical")
    copy_tree(session / "canonical", session / "candidate")
    prompt = (ROOT / task["prompt_path"]).read_bytes().decode("utf-8")
    if hashlib.sha256(prompt.encode()).hexdigest() != task["prompt_sha256"]:
        raise ValueError("alternative prompt hash mismatch")
    config = {"schema": "steward-alternative-context-v1", "task_id": task["task_id"],
              "canonical_base": task["canonical_base"], "prompt_sha256": task["prompt_sha256"],
              "context_id": context_id, "model_id": model_id,
              "configuration_sha256": configuration_sha256, "sandbox": asdict(sandbox),
              "source_hashes": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                for name in ("anticipatory_agents/steward_sandbox.py",
                                             "anticipatory_agents/steward_world.py",
                                             "studies/steward_alternative.py")}}
    write_json(session / "private_config.json", config)
    write_json(session / "public_task.json", {"task_id": task["task_id"], "prompt": prompt,
               "canonical_base": task["canonical_base"], "candidate_path": str(session / "candidate"),
               "instructions": "Work only in the exported candidate. Public tests use the specified CLI. No hidden/reference access."})
    return config


def public_run(session, run_id, targets):
    session = Path(session).resolve()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", run_id):
        raise ValueError("run ID must be one bounded alphanumeric identifier")
    config = read_json(session / "private_config.json")
    for name, expected in config["source_hashes"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("alternative execution implementation changed")
    directory = session / "public_runs" / run_id
    request = {"candidate_digest": tree_digest(session / "candidate"), "targets": targets}
    request_path, receipt_path = directory / "request.json", directory / "receipt.json"
    if request_path.exists():
        if read_json(request_path) != request:
            raise ValueError("run ID was used for a different tree/selection; choose a new ID")
        if not receipt_path.exists():
            raise ValueError("interrupted execution has no final receipt; do not automatically retry")
        receipt = read_json(receipt_path)
    else:
        if len(list((session / "public_runs").glob("*/request.json"))) >= 20:
            raise ValueError("prospective alternative-building limit of twenty public runs reached")
        write_json(request_path, request)
        receipt = run_pytest(session / "candidate", targets,
                             config=SandboxConfig(**config["sandbox"]), receipt_dir=directory)
        write_json(receipt_path, receipt)
    return {key: value for key, value in receipt.items() if key in (
        "valid", "status", "infrastructure_failure", "clean_pass", "exit_code", "failed_tests",
        "output", "output_truncated", "execution_seconds", "error", "collected")}


def grade_submission(session, oracle_overlay, output):
    """Called once by the evaluator after the independent context finishes."""
    session, output = Path(session).resolve(), Path(output).resolve()
    config = read_json(session / "private_config.json")
    for name, expected in config["source_hashes"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("alternative execution implementation changed before grading")
    if (output / "submission.json").exists():
        raise ValueError("this final submission was already frozen")
    output.mkdir(parents=True, exist_ok=True)
    # Validate paths and construct the immutable permitted-source view before
    # reading any candidate content into an archived patch.
    snapshot = make_grading_tree(session / "canonical", session / "candidate", output / "graded_tree",
                                 oracle_overlay=oracle_overlay)
    before = {p.relative_to(session / "canonical").as_posix(): p.read_bytes()
              for p in (session / "canonical/src/packaging").rglob("*.py")}
    after = {p.relative_to(output / "graded_tree").as_posix(): p.read_bytes()
             for p in (output / "graded_tree/src/packaging").rglob("*.py")}
    patch = {name: after[name].decode("utf-8") if name in after else None
             for name in sorted(before.keys() | after.keys()) if before.get(name) != after.get(name)}
    write_json(output / "patch.json", {"canonical_base": config["canonical_base"], "source_files": patch})
    submission = {**config, "candidate_tree_digest": tree_digest(session / "candidate"),
                  "graded_tree_digest": snapshot["tree_digest"], "patch_sha256": digest(patch),
                  "reference_or_hidden_exposed": False,
                  "independence_basis": "Fresh specified-model context, prompt and canonical tree only; hidden grading follows final submission."}
    write_json(output / "submission.json", submission)
    receipt = run_pytest(output / "graded_tree", config=SandboxConfig(**config["sandbox"]),
                         receipt_dir=output / "receipt")
    write_json(output / "receipt.json", receipt)
    result = {"context_id": config["context_id"], "model_id": config["model_id"],
              "configuration_sha256": config["configuration_sha256"],
              "hidden_pass": receipt.get("clean_pass") is True,
              "infrastructure_failure": receipt.get("infrastructure_failure", False),
              "reference_or_hidden_exposed": False,
              "patch_artifact": (output / "patch.json").relative_to(ROOT).as_posix(),
              "receipt_artifact": (output / "receipt.json").relative_to(ROOT).as_posix(),
              "submission_artifact": (output / "submission.json").relative_to(ROOT).as_posix()}
    write_json(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--target", action="append", default=[])
    args = parser.parse_args()
    print(json.dumps(public_run(args.session, args.run_id, args.target), indent=2))


if __name__ == "__main__":
    main()
