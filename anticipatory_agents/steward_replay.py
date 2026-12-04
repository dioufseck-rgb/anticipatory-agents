"""Replay broker observations/edits and verify retained execution receipts.

No repository code or tests execute here. RUNs consume recorded receipts;
fixed public/hidden grading trees are reconstructed and content-hashed.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile

from .serialization import digest, read_json
from .steward_sandbox import SandboxConfig
from .steward_world import RepositoryWorld, copy_tree, make_grading_tree, tree_digest


def verify_world_replay(session):
    session = Path(session).resolve()
    config = read_json(session / "config.json")
    relative_oracle = Path(config["oracle_overlay"])
    if relative_oracle.is_absolute() or ".." in relative_oracle.parts:
        raise ValueError("private oracle snapshot must be session-relative")
    oracle = session / relative_oracle
    if tree_digest(oracle) != config["oracle_tree_digest"]:
        raise ValueError("frozen oracle differs before receipt replay")
    intents, seen, observations, executions = {}, set(), 0, 0
    with tempfile.TemporaryDirectory(prefix="steward-receipt-replay-") as directory:
        directory = Path(directory)
        copy_tree(session / "canonical", directory / "canonical")
        copy_tree(session / "public", directory / "public")
        world = RepositoryWorld(directory / "candidate", directory / "canonical", directory / "public",
                                directory / "broker", history=config["history"],
                                sandbox=SandboxConfig(**config["sandbox"]))
        live_context = read_json(session / "broker/world.json")
        if world.context_digest != live_context["context_digest"]:
            raise ValueError("canonical/public/history context differs from its original broker context")
        for journal in sorted((session / "journal").glob("*.json")):
            entry = read_json(journal)
            for intent in entry["intents"]:
                if intent["id"] in intents:
                    raise ValueError("duplicate effect identity in journal")
                intents[intent["id"]] = intent
            event = entry["event"]
            if entry["rejected"]:
                continue
            summaries = (event["receipts"] if event["type"] == "RECEIPTS"
                         else [event["receipt"]] if event["type"] == "GRADE" else [])
            for summary in summaries:
                identity = summary["intent_id"]
                if identity not in intents or identity in seen:
                    raise ValueError("unknown or duplicate effect receipt")
                seen.add(identity)
                intent = intents[identity]
                key = hashlib.sha256(identity.encode()).hexdigest()
                raw_record = read_json(session / "broker/commands" / (key + ".json"))
                if raw_record["state"] != "completed" or raw_record["command_id"] != identity:
                    raise ValueError("receipt refers to an incomplete dispatch")
                raw = raw_record["receipt"]
                if digest(raw) != summary["raw_receipt_sha256"]:
                    raise ValueError("retained raw receipt differs from engine observation")
                expected_request_digest = digest({"request": raw_record["request"],
                                                  "context": world.context_digest})
                if expected_request_digest != raw_record["request_digest"]:
                    raise ValueError("broker request/context digest mismatch")
                if intent["op"] == "command":
                    expected_request = {"kind": "command", "command": intent["command"]}
                    if raw_record["request"] != expected_request:
                        raise ValueError("broker command differs from the controller intent")
                    if intent["command"]["op"] == "RUN":
                        executions += 1
                    else:
                        reproduced = world.execute(identity, intent["command"])
                        if reproduced != raw:
                            raise ValueError("non-execution broker receipt did not replay exactly: " + identity)
                        observations += 1
                elif intent["op"] in ("public_precheck", "trusted_grade"):
                    public = intent["op"] == "public_precheck"
                    expected_request = ({"kind": "public_precheck"} if public else {
                        "kind": "trusted_grade", "oracle_digest": tree_digest(oracle),
                        "targets": [], "canonical_base_only": False})
                    if raw_record["request"] != expected_request:
                        raise ValueError("grading/precheck request differs from the frozen operation")
                    reconstructed = make_grading_tree(
                        world.public_base if public else world.canonical_base, world.root,
                        directory / ("check-" + key), oracle_overlay=None if public else oracle)
                    if raw.get("tree_digest") != reconstructed["tree_digest"]:
                        raise ValueError("tested source/test tree differs from its reconstructed digest")
                    if raw.get("source_files_changed") != reconstructed["source_files_changed"]:
                        raise ValueError("graded source file list differs")
                    executions += 1
                else:
                    raise ValueError("unknown effect in receipt replay")
        candidate_digest = tree_digest(world.root)
        if candidate_digest != tree_digest(session / "candidate"):
            raise ValueError("final candidate differs from replayed successful edits")
        unreceived = sorted(set(intents) - seen)
        if unreceived:
            raise ValueError("effects lack reconciled final receipts: " + ", ".join(unreceived))
    return {"exact": True, "non_execution_receipts_reproduced": observations,
            "execution_receipts_consumed": executions, "candidate_tree_digest": candidate_digest,
            "repository_tests_rerun": 0,
            "scope": "Broker observations and edits reproduced; stored RUN results consumed; fixed grading trees verified."}
