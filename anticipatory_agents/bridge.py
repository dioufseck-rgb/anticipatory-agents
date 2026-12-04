"""One file/command bridge for every configured anticipatory-agent domain.

The controller receives a public request, never the experiment configuration or
the simulator state. Session files are a research interface, not a security
sandbox. A session has one writer; each JSON replacement is atomic. Recorded
replay checks the configured V0.9 protocol and performs no fresh LLM inference.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import time

from .runtime import AgentRuntime, available_profiles
from .serialization import (canonical, digest, parse_json as _parse_json,
                            read_json, write_json)


PROTOCOL = "anticipatory-bridge-v0.9"


def _write_bytes(path, content):
    """Replace a file without exposing a partially written value."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".",
                                         suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _load_runtime(session):
    """Restore the saved configuration; never reopen the original profile file."""
    session = Path(session)
    configuration = read_json(session / "private/config.json")
    metadata = read_json(session / "private/session_metadata.json")
    if metadata.get("protocol") != PROTOCOL:
        raise ValueError("Session does not use the V0.9 bridge protocol; use its legacy bridge")
    if digest(configuration) != metadata.get("configuration_sha256"):
        raise ValueError("Session configuration does not match its recorded hash")
    runtime = AgentRuntime.from_config(configuration)
    if runtime.domain != metadata.get("domain"):
        raise ValueError("Session domain does not match its recorded configuration")
    return runtime, metadata


def _views(runtime, state):
    episode = runtime.public_episode(state)
    return {
        "request": runtime.packet(state),
        "episode": episode,
        "observations": copy.deepcopy(episode.get("observations", [])),
        "organization": runtime.organization(state),
        "evaluation": runtime.summary(state, evaluator=True),
    }


def _publish(session, runtime, state, result=None):
    views = _views(runtime, state)
    write_json(session / "private/evaluation.json", views["evaluation"])
    for name in ("request", "episode", "observations", "organization"):
        write_json(session / "public" / (name + ".json"), views[name])
    if result is not None:
        write_json(session / "public/last_result.json", result)
    return views["request"]


def start(session, *, config="contact", overrides=None, provider="unspecified"):
    """Create one episode from a registered profile or a JSON configuration.

    ``overrides`` are initialization arguments, such as a private test scenario
    or a supplied case. They are retained only in private session metadata.
    """
    session = Path(session)
    if any((session / name).exists() for name in ("private", "public", "transcript")):
        raise ValueError("session already exists; choose a new path")
    if overrides is not None and not isinstance(overrides, dict):
        raise ValueError("initialization overrides must be an object")
    overrides = copy.deepcopy(overrides or {})
    runtime = AgentRuntime.from_config(config)
    state = runtime.new_state(**overrides)
    # Serialization and view creation are checked before any session is made.
    configuration = copy.deepcopy(runtime.config)
    canonical(configuration)
    canonical(overrides)
    canonical(state)
    views = _views(runtime, state)
    for value in views.values():
        canonical(value)
    for name in ("public", "private", "responses", "transcript"):
        (session / name).mkdir(parents=True, exist_ok=True)
    write_json(session / "private/config.json", configuration)
    write_json(session / "private/initial_state.json", state)
    write_json(session / "private/state.json", state)
    write_json(session / "private/session_metadata.json", {
        "protocol": PROTOCOL,
        "domain": runtime.domain,
        "provider": provider,
        "configuration_sha256": digest(configuration),
        "initial_state_sha256": digest(state),
        "initialization_overrides": overrides,
        "initialization_overrides_sha256": digest(overrides),
        "is_security_sandbox": False,
        "pure_inference_latency_measured": False,
        "token_usage_measured": False,
    })
    request = _publish(session, runtime, state)
    result = {"session": str(session), "domain": runtime.domain,
              "public_request": str(session / "public/request.json"),
              "public_organization": str(session / "public/organization.json"),
              "done": request["done"]}
    if "packet_id" in request:
        result["packet_id"] = request["packet_id"]
    return result


def _apply_raw(runtime, state, raw):
    try:
        decision = _parse_json(raw.decode("utf-8"))
        # The kernel is transactional. This additional boundary also protects
        # the saved state if a future registered adapter raises after mutation.
        updated, result = runtime.apply_decision(copy.deepcopy(state), decision)
        canonical(updated)
        canonical(result)
        return updated, {"accepted": True, "result": result}, decision
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError) as error:
        updated = copy.deepcopy(state)
        updated["invalid_decisions"].append({
            "at_decision": state["decision_index"], "error": str(error),
            "response_sha256": hashlib.sha256(raw).hexdigest(),
        })
        return updated, {"accepted": False, "error": str(error)}, None


def _attempts(session):
    attempts = sorted((session / "transcript").glob("attempt-*"))
    for number, attempt in enumerate(attempts):
        if attempt.name != f"attempt-{number:06d}" or not attempt.is_dir():
            raise ValueError("Transcript attempt sequence is not contiguous")
    return attempts


def step(session, decision_path, *, provider="unspecified"):
    """Submit one raw controller response and retain its exact bytes."""
    session = Path(session)
    runtime, metadata = _load_runtime(session)
    state = read_json(session / "private/state.json")
    request = runtime.packet(state)
    if request["done"]:
        raise ValueError("episode already ended")
    raw = Path(decision_path).read_bytes()
    attempts = _attempts(session)
    if attempts and not (attempts[-1] / "metadata.json").is_file():
        raise ValueError("Previous transcript attempt is incomplete; inspect the session before continuing")
    expected_state_hash = (read_json(attempts[-1] / "metadata.json").get("post_state_sha256")
                           if attempts else metadata.get("initial_state_sha256"))
    if digest(state) != expected_state_hash:
        raise ValueError("Session state does not match its last recorded checkpoint; replay before continuing")
    updated, result, decision = _apply_raw(runtime, state, raw)
    views = _views(runtime, updated)
    attempt = session / "transcript" / f"attempt-{len(attempts):06d}"
    attempt.mkdir()
    write_json(attempt / "request.json", request)
    _write_bytes(attempt / "response.txt", raw)
    if decision is not None:
        write_json(attempt / "decision.json", decision)
    write_json(attempt / "result.json", result)
    write_json(attempt / "metadata.json", {
        "protocol": PROTOCOL,
        "provider": provider,
        "accepted": result["accepted"],
        "configuration_sha256": metadata["configuration_sha256"],
        "request_sha256": digest(request),
        "response_sha256": hashlib.sha256(raw).hexdigest(),
        "pre_state_sha256": digest(state),
        "post_state_sha256": digest(updated),
        "post_episode_sha256": digest(views["episode"]),
        "post_organization_sha256": digest(views["organization"]),
        "tokens": None,
        "pure_inference_latency_seconds": None,
        "recorded_at_unix": time.time(),
    })
    write_json(session / "private/state.json", updated)
    current_request = _publish(session, runtime, updated, result)
    return {"accepted": result["accepted"], "done": current_request["done"],
            "error": result.get("error"), "summary": runtime.summary(updated),
            "public_request": str(session / "public/request.json")}


def inspect(session):
    """Return only the current controller-facing state and organization."""
    session = Path(session)
    runtime, _ = _load_runtime(session)
    state = read_json(session / "private/state.json")
    return {"request": runtime.packet(state),
            "organization": runtime.organization(state),
            "summary": runtime.summary(state)}


def replay(session):
    """Verify the complete recorded run under its saved configuration."""
    session = Path(session)
    mismatches = []
    accepted = rejected = 0
    state = None
    episode_hash = None
    try:
        runtime, session_metadata = _load_runtime(session)
        state = read_json(session / "private/initial_state.json")
        if digest(state) != session_metadata.get("initial_state_sha256"):
            mismatches.append("initial_state_hash")
        if digest(session_metadata.get("initialization_overrides")) != session_metadata.get("initialization_overrides_sha256"):
            mismatches.append("initialization_overrides_hash")
        final_result = None
        for attempt in _attempts(session):
            request = runtime.packet(state)
            metadata = read_json(attempt / "metadata.json")
            raw = (attempt / "response.txt").read_bytes()
            checks = {
                "protocol": metadata.get("protocol") == PROTOCOL,
                "configuration": metadata.get("configuration_sha256") == session_metadata["configuration_sha256"],
                "request": request == read_json(attempt / "request.json") and digest(request) == metadata.get("request_sha256"),
                "response_hash": hashlib.sha256(raw).hexdigest() == metadata.get("response_sha256"),
                "pre_state": digest(state) == metadata.get("pre_state_sha256"),
            }
            state, result, decision = _apply_raw(runtime, state, raw)
            final_result = result
            checks.update({
                "result": result == read_json(attempt / "result.json"),
                "accepted_metadata": result["accepted"] == metadata.get("accepted"),
                "post_state": digest(state) == metadata.get("post_state_sha256"),
                "episode": digest(runtime.public_episode(state)) == metadata.get("post_episode_sha256"),
                "organization": digest(runtime.organization(state)) == metadata.get("post_organization_sha256"),
            })
            decision_path = attempt / "decision.json"
            if decision is not None:
                checks["decision"] = decision_path.is_file() and decision == read_json(decision_path)
            else:
                checks["unexpected_decision"] = not decision_path.exists()
            mismatches.extend(attempt.name + ":" + key for key, matched in checks.items() if not matched)
            accepted += int(result["accepted"])
            rejected += int(not result["accepted"])
        views = _views(runtime, state)
        for name in ("request", "episode", "observations", "organization"):
            if views[name] != read_json(session / "public" / (name + ".json")):
                mismatches.append("final_public_" + name)
        if final_result is not None and final_result != read_json(session / "public/last_result.json"):
            mismatches.append("final_public_result")
        if state != read_json(session / "private/state.json"):
            mismatches.append("final_private_state")
        if views["evaluation"] != read_json(session / "private/evaluation.json"):
            mismatches.append("final_private_evaluation")
        episode_hash = digest(views["episode"])
    except (ValueError, TypeError, KeyError, OSError, UnicodeError, OverflowError) as error:
        mismatches.append("unreadable_or_incompatible_session: " + str(error))
    return {"matched": not mismatches, "accepted_decisions": accepted,
            "rejected_decisions": rejected, "mismatches": mismatches,
            "fresh_llm_inference": False, "episode_sha256": episode_hash,
            "protocol": PROTOCOL}


def command(session, command_text, *, provider="external_command", max_invalid=3):
    """Run an external controller, sending one public packet on standard input."""
    session = Path(session)
    if isinstance(max_invalid, bool) or not isinstance(max_invalid, int) or max_invalid < 1:
        raise ValueError("max_invalid must be a positive integer")
    if not isinstance(command_text, str) or not command_text.strip():
        raise ValueError("controller command must be nonempty text")
    arguments = shlex.split(command_text)
    consecutive_invalid = 0
    while True:
        request = inspect(session)["request"]
        if request["done"]:
            return {"done": True, "summary": request["summary"]}
        process = subprocess.run(arguments, input=canonical(request).encode("utf-8"),
                                 capture_output=True, check=False, timeout=60)
        if process.returncode:
            raise RuntimeError("Controller command failed; stderr was not copied into the public transcript")
        response = session / "responses" / f"command-{len(_attempts(session)):06d}.json"
        _write_bytes(response, process.stdout)
        result = step(session, response, provider=provider)
        consecutive_invalid = 0 if result["accepted"] else consecutive_invalid + 1
        if consecutive_invalid >= max_invalid:
            raise RuntimeError("Controller repeatedly returned invalid decisions; episode retained for inspection")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("profiles", help="List registered domain configuration profiles")
    begin = sub.add_parser("start", help="Start a configured episode")
    begin.add_argument("--session", type=Path, required=True)
    begin.add_argument("--config", default="contact", help="Registered profile name or JSON configuration path")
    begin.add_argument("--provider", default="unspecified")
    for name in ("scenario", "layout", "agent-id"):
        begin.add_argument("--" + name)
    for name in ("hours", "start-origin", "diagnostic-budget", "plan-budget", "revision-budget"):
        begin.add_argument("--" + name, type=int)
    advance = sub.add_parser("step", help="Submit one raw JSON decision")
    advance.add_argument("--session", type=Path, required=True)
    advance.add_argument("--decision", type=Path, required=True)
    advance.add_argument("--provider", default="unspecified")
    for mode in ("replay", "inspect"):
        current = sub.add_parser(mode)
        current.add_argument("--session", type=Path, required=True)
    external = sub.add_parser("command", help="Run a controller executable using public packets")
    external.add_argument("--session", type=Path, required=True)
    external.add_argument("--command", required=True)
    external.add_argument("--provider", default="external_command")
    external.add_argument("--max-invalid", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        if args.mode == "profiles":
            result = {"profiles": available_profiles(), "protocol": PROTOCOL}
        elif args.mode == "start":
            names = ("scenario", "layout", "agent_id", "hours", "start_origin",
                     "diagnostic_budget", "plan_budget", "revision_budget")
            overrides = {name: getattr(args, name) for name in names if getattr(args, name) is not None}
            result = start(args.session, config=args.config, overrides=overrides, provider=args.provider)
        elif args.mode == "step":
            result = step(args.session, args.decision, provider=args.provider)
        elif args.mode == "replay":
            result = replay(args.session)
        elif args.mode == "inspect":
            result = inspect(args.session)
        else:
            result = command(args.session, args.command, provider=args.provider, max_invalid=args.max_invalid)
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(2, "error: " + str(error) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    return 1 if args.mode == "replay" and not result["matched"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
