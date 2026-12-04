"""A two-actor journal for externally generated conversational replies.

Controller decisions use the unchanged configured runtime and shared kernel.
Partner replies enter through a separate detached environment transition. Replay
injects the recorded external inputs; it never claims to regenerate an LLM's
responses. Actor directories are a research protocol, not an OS access boundary.
"""

from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import time

from .runtime import AgentRuntime
from .serialization import canonical, digest, parse_json, read_json, write_json


PROTOCOL = "conversation-dual-actor-v0.11"
ROLES = ("controller", "partner")
MAX_RESPONSE_BYTES = 128_000
SOURCE_FILES = (
    "kernel.py", "runtime.py", "serialization.py", "domain_registry.py",
    "conversation_cases.py", "conversation_agent.py", "conversation_bridge.py",
)


def _sources():
    root = Path(__file__).resolve().parent
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in SOURCE_FILES}


def _role(role):
    if role not in ROLES:
        raise ValueError("role must be controller or partner")
    return role


def _request_path(session, role):
    return Path(session) / ("public" if _role(role) == "controller" else "partner") / "request.json"


@contextmanager
def _lock(session, *, exclusive):
    """A short nonblocking lock, automatically released on process termination."""
    path = Path(session) / ".conversation-writer.lock"
    with path.open("a+b") as stream:
        try:
            fcntl.flock(stream.fileno(), (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Session is busy; retry after its current operation finishes") from None
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _write_bytes(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _load_runtime(session):
    session = Path(session)
    configuration = read_json(session / "private/config.json")
    metadata = read_json(session / "private/session_metadata.json")
    if metadata.get("protocol") != PROTOCOL:
        raise ValueError("Session does not use the two-actor conversation protocol")
    if digest(configuration) != metadata.get("configuration_sha256"):
        raise ValueError("Saved configuration does not match its recorded identity")
    if digest(metadata.get("initialization_overrides")) != metadata.get("initialization_overrides_sha256"):
        raise ValueError("Saved initialization overrides do not match their recorded identity")
    if _sources() != metadata.get("sources") or digest(metadata.get("sources")) != metadata.get("source_set_sha256"):
        raise ValueError("Conversation source differs from the source recorded at session start")
    runtime = AgentRuntime.from_config(configuration)
    if runtime.domain != "conversation" or metadata.get("domain") != "conversation":
        raise ValueError("This broker only operates the conversation domain")
    return runtime, metadata


def _views(runtime, state):
    api = runtime.definition.api()
    episode = runtime.public_episode(state)
    result = {
        "controller_request": runtime.packet(state),
        "partner_request": api.partner_packet(state),
        "organization": runtime.organization(state),
        "episode": episode,
        "dialogue": copy.deepcopy(episode.get("dialogue", [])),
        "evaluation": runtime.summary(state, evaluator=True),
    }
    for value in result.values():
        canonical(value)
    return result


VIEW_PATHS = {
    "controller_request": "public/request.json",
    "partner_request": "partner/request.json",
    "organization": "public/organization.json",
    "episode": "public/episode.json",
    "dialogue": "public/dialogue.json",
    "evaluation": "private/evaluation.json",
}


def _ready(request, role):
    if request.get("done"):
        return False
    if role == "partner":
        return request.get("ready") is True
    return request.get("phase") == "controller" and not request.get("awaiting_partner", False)


def _receipt(role, result, views):
    request = views[role + "_request"]
    # The partner must not receive a controller summary or its mode/models.
    receipt = {"accepted": result["accepted"], "error": result.get("error"),
               "done": bool(request["done"]), "ready": _ready(request, role)}
    if role == "controller":
        receipt["result"] = copy.deepcopy(result.get("result"))
    return receipt


def _publish(session, views, *, role=None, result=None):
    session = Path(session)
    for name, relative in VIEW_PATHS.items():
        write_json(session / relative, views[name])
    if role is not None:
        destination = "public" if role == "controller" else "partner"
        write_json(session / destination / "last_result.json", _receipt(role, result, views))


def start(session, *, config="conversation", scenario=None, mode=None, overrides=None, provider="unspecified"):
    """Create a new conversation session; no dialogue is invented or generated."""
    if overrides is not None and not isinstance(overrides, dict):
        raise ValueError("Initialization overrides must be an object")
    options = copy.deepcopy(overrides or {})
    for name, value in (("scenario", scenario), ("mode", mode)):
        if value is not None:
            if name in options and options[name] != value:
                raise ValueError("Conflicting initialization value for " + name)
            options[name] = value
    runtime = AgentRuntime.from_config(config)
    if runtime.domain != "conversation":
        raise ValueError("This broker requires a conversation configuration")
    state = runtime.new_state(**options)
    views = _views(runtime, state)
    configuration = runtime.config
    canonical(options)
    canonical(state)
    sources = _sources()
    session = Path(session)
    session.mkdir(parents=True, exist_ok=True)
    with _lock(session, exclusive=True):
        if any((session / name).exists() for name in ("private", "public", "partner", "responses", "partner-responses", "transcript")):
            raise ValueError("Session already exists; choose a new path")
        for name in ("private", "public", "partner", "responses", "partner-responses", "transcript"):
            (session / name).mkdir()
        write_json(session / "private/config.json", configuration)
        write_json(session / "private/initial_state.json", state)
        write_json(session / "private/state.json", state)
        write_json(session / "private/session_metadata.json", {
            "protocol": PROTOCOL, "domain": "conversation", "provider": provider,
            "configuration_sha256": digest(configuration), "initial_state_sha256": digest(state),
            "initialization_overrides": options, "initialization_overrides_sha256": digest(options),
            "sources": sources, "source_set_sha256": digest(sources),
            "recorded_at_unix": time.time(), "is_security_sandbox": False,
            "token_usage_measured": False, "pure_inference_latency_measured": False,
        })
        _publish(session, views)
    return {"session": str(session), "domain": "conversation", "protocol": PROTOCOL,
            "controller_request": str(_request_path(session, "controller")),
            "partner_request": str(_request_path(session, "partner")),
            "done": views["controller_request"]["done"]}


def _attempts(session):
    attempts = sorted((Path(session) / "transcript").glob("attempt-*"))
    for index, attempt in enumerate(attempts):
        if not attempt.is_dir() or attempt.name != f"attempt-{index:06d}":
            raise ValueError("Joint transcript attempt sequence is not contiguous")
    return attempts


def _check_checkpoint(session, metadata, state, views, attempts):
    if attempts:
        last = attempts[-1]
        if not all((last / name).is_file() for name in ("request.json", "response.txt", "result.json", "metadata.json")):
            raise ValueError("Previous transcript attempt is incomplete; preserve it and inspect before continuing")
        expected = read_json(last / "metadata.json").get("post_state_sha256")
    else:
        expected = metadata["initial_state_sha256"]
    if digest(state) != expected:
        raise ValueError("State differs from its last recorded checkpoint; replay before continuing")
    for name, relative in VIEW_PATHS.items():
        if read_json(Path(session) / relative) != views[name]:
            raise ValueError("Published view differs from the recorded state: " + relative)


def _apply_raw(runtime, state, raw, role):
    submitted = None
    try:
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Response exceeds the 128000-byte protocol limit")
        parsed = parse_json(raw.decode("utf-8"))
        canonical(parsed)
        submitted = parsed
        request = runtime.packet(state) if role == "controller" else runtime.definition.api().partner_packet(state)
        if request.get("done"):
            raise ValueError("Conversation has already ended")
        if not _ready(request, role):
            raise ValueError("This actor is not ready for a submission")
        working = copy.deepcopy(state)
        if role == "controller":
            updated, result = runtime.apply_decision(working, submitted)
        else:
            updated, result = runtime.definition.api().receive_partner_reply(working, submitted)
        canonical(updated)
        canonical(result)
        return updated, {"accepted": True, "result": result}, submitted
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError, RecursionError) as error:
        # Invalid actor submissions never alter models, budgets, phase, clock,
        # or the next actor's request. Rejections belong to the broker journal.
        return copy.deepcopy(state), {"accepted": False, "error": str(error)}, submitted


def submit(session, role, response_path, *, provider="unspecified"):
    """Apply one actor's exact response under an exclusive short session lock."""
    role = _role(role)
    session = Path(session)
    raw = Path(response_path).read_bytes()
    with _lock(session, exclusive=True):
        runtime, metadata = _load_runtime(session)
        state = read_json(session / "private/state.json")
        views_before = _views(runtime, state)
        attempts = _attempts(session)
        _check_checkpoint(session, metadata, state, views_before, attempts)
        request = views_before[role + "_request"]
        updated, result, submitted = _apply_raw(runtime, state, raw, role)
        views_after = _views(runtime, updated)
        attempt = session / "transcript" / f"attempt-{len(attempts):06d}"
        attempt.mkdir()
        write_json(attempt / "request.json", request)
        _write_bytes(attempt / "response.txt", raw)
        if submitted is not None:
            # Use the already validated compact encoding. Pretty-printing an
            # invalid, deeply nested submission can itself exceed recursion.
            _write_bytes(attempt / "submitted.json", (canonical(submitted) + "\n").encode("utf-8"))
        write_json(attempt / "result.json", result)
        write_json(session / "private/state.json", updated)
        _publish(session, views_after, role=role, result=result)
        # Metadata is the commit marker. A crash before this final atomic write
        # leaves an incomplete attempt, which later mutations refuse to hide.
        write_json(attempt / "metadata.json", {
            "protocol": PROTOCOL, "role": role, "provider": provider, "accepted": result["accepted"],
            "configuration_sha256": metadata["configuration_sha256"],
            "source_set_sha256": metadata["source_set_sha256"],
            "request_sha256": digest(request), "response_sha256": hashlib.sha256(raw).hexdigest(),
            "pre_state_sha256": digest(state), "post_state_sha256": digest(updated),
            "post_episode_sha256": digest(views_after["episode"]),
            "post_organization_sha256": digest(views_after["organization"]),
            "post_controller_request_sha256": digest(views_after["controller_request"]),
            "post_partner_request_sha256": digest(views_after["partner_request"]),
            "recorded_at_unix": time.time(), "tokens": None, "pure_inference_latency_seconds": None,
        })
        answer = _receipt(role, result, views_after)
        answer.update({"role": role, "request_path": str(_request_path(session, role)),
                       "attempt": attempt.name})
        if role == "controller":
            answer["summary"] = runtime.summary(updated)
    return answer


def controller(session, response_path, *, provider="unspecified"):
    return submit(session, "controller", response_path, provider=provider)


def partner(session, response_path, *, provider="unspecified"):
    return submit(session, "partner", response_path, provider=provider)


def inspect(session, *, role="controller"):
    """Read only the selected actor's published view; never expose both actors."""
    role = _role(role)
    answer = {"role": role, "request": read_json(_request_path(session, role))}
    if role == "controller":
        answer["organization"] = read_json(Path(session) / "public/organization.json")
    return answer


def wait_for_turn(session, *, role="controller", timeout=20):
    """Bounded read-only polling of one actor's atomically published request."""
    role = _role(role)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 <= timeout <= 20 or not math.isfinite(timeout):
        raise ValueError("timeout must be a finite number from 0 through 20 seconds")
    path = _request_path(session, role)
    deadline = time.monotonic() + timeout
    while True:
        request = read_json(path)
        done, ready = bool(request.get("done")), _ready(request, role)
        if done or ready or time.monotonic() >= deadline:
            return {"role": role, "status": "done" if done else "ready" if ready else "timeout",
                    "done": done, "ready": ready, "request_path": str(path)}
        time.sleep(min(.1, max(0, deadline - time.monotonic())))


def replay(session):
    """Replay recorded controller and environment inputs, without new inference."""
    session = Path(session)
    mismatches = []
    counts = {role: {"accepted": 0, "rejected": 0} for role in ROLES}
    episode_hash = None
    exact_checks = 0

    def check(label, actual, expected):
        nonlocal exact_checks
        exact_checks += 1
        if canonical(actual) != canonical(expected):
            mismatches.append(label)

    try:
        with _lock(session, exclusive=False):
            runtime, metadata = _load_runtime(session)
            state = read_json(session / "private/initial_state.json")
            check("initial_state_identity", digest(state), metadata["initial_state_sha256"])
            check("reconstructed_initial_state", state, runtime.new_state(**metadata["initialization_overrides"]))
            last_receipts = {}
            for attempt in _attempts(session):
                event = read_json(attempt / "metadata.json")
                role = _role(event.get("role"))
                views = _views(runtime, state)
                request = views[role + "_request"]
                raw = (attempt / "response.txt").read_bytes()
                for name, actual, expected in (
                    ("protocol", event.get("protocol"), PROTOCOL),
                    ("configuration", event.get("configuration_sha256"), metadata["configuration_sha256"]),
                    ("source", event.get("source_set_sha256"), metadata["source_set_sha256"]),
                    ("request", read_json(attempt / "request.json"), request),
                    ("request_hash", event.get("request_sha256"), digest(request)),
                    ("raw_response_hash", event.get("response_sha256"), hashlib.sha256(raw).hexdigest()),
                    ("pre_state", event.get("pre_state_sha256"), digest(state)),
                ):
                    check(attempt.name + ":" + name, actual, expected)
                state, result, submitted = _apply_raw(runtime, state, raw, role)
                views = _views(runtime, state)
                check(attempt.name + ":result", read_json(attempt / "result.json"), result)
                check(attempt.name + ":acceptance", event.get("accepted"), result["accepted"])
                check(attempt.name + ":post_state", event.get("post_state_sha256"), digest(state))
                for view, field in (("episode", "post_episode_sha256"), ("organization", "post_organization_sha256"),
                                    ("controller_request", "post_controller_request_sha256"),
                                    ("partner_request", "post_partner_request_sha256")):
                    check(attempt.name + ":" + view, event.get(field), digest(views[view]))
                submitted_path = attempt / "submitted.json"
                if submitted is not None:
                    check(attempt.name + ":submitted", read_json(submitted_path), submitted)
                else:
                    check(attempt.name + ":no_parsed_response", submitted_path.exists(), False)
                last_receipts[role] = _receipt(role, result, views)
                counts[role]["accepted" if result["accepted"] else "rejected"] += 1
            views = _views(runtime, state)
            check("final_private_state", read_json(session / "private/state.json"), state)
            for name, relative in VIEW_PATHS.items():
                check("final_view:" + name, read_json(session / relative), views[name])
            for role, receipt in last_receipts.items():
                directory = "public" if role == "controller" else "partner"
                check("last_receipt:" + role, read_json(session / directory / "last_result.json"), receipt)
            episode_hash = digest(views["episode"])
    except (ValueError, TypeError, KeyError, OSError, UnicodeError, OverflowError, RecursionError) as error:
        mismatches.append("unreadable_or_incompatible_session: " + str(error))
    return {"protocol": PROTOCOL, "matched": not mismatches, "mismatches": mismatches,
            "actors": counts, "accepted_decisions": counts["controller"]["accepted"],
            "accepted_partner_replies": counts["partner"]["accepted"],
            "rejected_submissions": sum(values["rejected"] for values in counts.values()),
            "exact_checks": exact_checks, "episode_sha256": episode_hash,
            "fresh_llm_inference": False,
            "scope": "Exact replay of recorded external inputs; not regeneration of the LLM conversation."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("start")
    create.add_argument("--session", type=Path, required=True)
    create.add_argument("--config", default="conversation")
    create.add_argument("--scenario", choices=("depth", "variety"))
    create.add_argument("--mode", choices=("anticipatory", "ordinary"))
    create.add_argument("--provider", default="unspecified")
    for role in ROLES:
        current = commands.add_parser(role)
        current.add_argument("--session", type=Path, required=True)
        current.add_argument("--response", "--decision" if role == "controller" else "--reply", dest="response", type=Path, required=True)
        current.add_argument("--provider", default="unspecified")
    for name in ("inspect", "wait", "replay"):
        current = commands.add_parser(name)
        current.add_argument("--session", type=Path, required=True)
        if name != "replay":
            current.add_argument("--role", choices=ROLES, default="controller")
        if name == "wait":
            current.add_argument("--timeout", type=float, default=20)
    args = parser.parse_args(argv)
    try:
        if args.command == "start":
            result = start(args.session, config=args.config, scenario=args.scenario, mode=args.mode, provider=args.provider)
        elif args.command in ROLES:
            result = submit(args.session, args.command, args.response, provider=args.provider)
        elif args.command == "inspect":
            result = inspect(args.session, role=args.role)
        elif args.command == "wait":
            result = wait_for_turn(args.session, role=args.role, timeout=args.timeout)
        else:
            result = replay(args.session)
    except (ValueError, TypeError, KeyError, OSError, RuntimeError) as error:
        parser.exit(2, "error: " + str(error) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    return 1 if args.command == "replay" and not result["matched"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
