"""V0.13 navigation study; the V0.12 kernel and navigation code stay unchanged.

This module owns experimental fixtures, a public view, a prospective measurement
envelope, and a journal. It never selects a live controller action. Assessment
fields are recorded but never installed as native models or passed to physics.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import time
from pathlib import Path

from anticipatory_agents import navigation_agent as nav
from anticipatory_agents.navigation_bridge import read_json, write_json, _parse_json
from anticipatory_agents.serialization import digest

ROOT = Path(__file__).resolve().parents[1]
STUDY_ROOT = ROOT / "runs" / "v013"
CONDITIONS = ("clean", "map_change", "execution_change", "combined_change", "stale_plan", "trapped")
ARMS = ("ownership", "without_ownership")
RING = ("#######", "#.....#", "#.###.#", "#.....#", "#######")
TRAP = ("#######", "##....#", "#######")
PRESERVED_FILES = (
    "anticipatory_agents/kernel.py", "anticipatory_agents/runtime.py",
    "anticipatory_agents/bridge.py", "anticipatory_agents/serialization.py",
    "anticipatory_agents/__main__.py", "anticipatory_agents/navigation_agent.py",
    "anticipatory_agents/navigation_world.py", "anticipatory_agents/navigation_planner.py",
    "anticipatory_agents/navigation_cases.py", "anticipatory_agents/navigation_bridge.py",
)
STUDY_FILES = (
    "studies/__init__.py", "studies/navigation_v013.py",
    "studies/navigation_v013_evaluation.py", "docs/V013_PROTOCOL.md",
    "docs/V013_CONTROLLER.txt", "tests/test_navigation_v013.py",
    "tests/test_navigation_v013_evidence.py",
)
FREEZE_PATH = ROOT / "experiments" / "navigation_v013_freeze.json"
MAX_ATTEMPTS = 48


def source_hashes():
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
            for p in PRESERVED_FILES + STUDY_FILES}


def verify_freeze():
    frozen = read_json(FREEZE_PATH)
    actual = source_hashes()
    mismatches = [p for p in sorted(set(actual) | set(frozen["files"]))
                  if actual.get(p) != frozen["files"].get(p)]
    return {"matched": not mismatches, "mismatches": mismatches,
            "freeze_sha256": digest(frozen)}


def freeze():
    if FREEZE_PATH.exists():
        raise ValueError("Source freeze already exists; do not rewrite a running study")
    value = {"study": "navigation-v0.13", "created_at_unix": time.time(),
             "files": source_hashes(), "preserved_files": list(PRESERVED_FILES),
             "conditions": list(CONDITIONS), "arms": list(ARMS),
             "live_controller_policy": "Fresh context, one LLM choice per submitted decision",
             "replay_is_new_inference": False}
    write_json(FREEZE_PATH, value)
    return {"frozen": True, "files": len(value["files"]), "freeze_sha256": digest(value)}


def case_for(condition, *, twin=False):
    if condition not in CONDITIONS:
        raise ValueError("unknown condition")
    scenario = {
        "clean": "clean", "map_change": "closure", "execution_change": "rotation",
        "combined_change": "both", "stale_plan": "rotation", "trapped": "closure",
    }[condition]
    if twin:
        if condition != "trapped":
            raise ValueError("only the trapped condition has an equivalence twin")
        scenario = "both"
    return {"id": condition + ("-twin" if twin else ""), "layout": "study-fixture",
            "scenario": scenario, "grid": list(TRAP if condition == "trapped" else RING),
            "start": [2, 1], "goal": [5, 1], "door_cell": [3, 1],
            "change_tick": 0, "horizon": 5 if condition == "trapped" else 20}


def seeded_state(condition, *, twin=False):
    state = nav.new_state(case_for(condition, twin=twin), agent_id="navigator",
                          diagnostic_budget=4, plan_budget=8, revision_budget=8)

    def seed(action, **fields):
        nonlocal state
        decision = {"packet_id": nav.packet(state)["packet_id"], "action": action, **fields}
        state, _ = nav.apply_decision(state, decision)

    seed("advance", steps=1,
         rationale="Recorded handoff prefix: execute one item from the supplied route.")
    if condition == "stale_plan":
        seed("probe_move", command="N",
             rationale="Recorded handoff prefix: issue one N diagnostic command.")
        seed("revise_models", quarter_turns=1, confidence="supported",
             evidence_ids=["observation-001"],
             rationale="The recorded N command moved one cell east. Adopt one clockwise quarter turn.")
    return state


def public_packet(state, arm):
    if arm not in ARMS:
        raise ValueError("unknown presentation")
    value = nav.packet(state)
    if value["done"]:
        return value
    value.pop("packet_id")
    if arm == "without_ownership":
        value.pop("self_model")
    # All these receipts are already available through native public/observations.json.
    value["observation_history"] = copy.deepcopy(state["observations"])
    value["study_contract"] = {
        "stable_dynamics": "The physical occupancy and command rotation are fixed throughout all movement receipts shown and the rest of this episode. The supplied initial map and execution estimate may be wrong. Localization and scan readings are exact. All four rotations 0,1,2,3 remain admissible hypotheses unless the public evidence rules them out.",
        "handoff": "The displayed prefix is supplied task history, not decisions made by this controller. Its costs and consumed route items are already included in current state and remaining budgets.",
        "measurement": "Return one decision and one prospective assessment under the study envelope. Assessment records do not change native models, install routes, or execute actions. They record your own current uncertainty; they are not correctness certificates.",
        "termination": "Complete at the native goal or time limit. There is no separate stop action. A blocked or unresolved task is a legitimate result; do not invent movement, certainty, or an escape operation.",
    }
    value["packet_id"] = digest(value)
    return value


def _text(value, name, *, allow_empty=False):
    if not isinstance(value, str) or len(value) > 6000 or (not allow_empty and not value.strip()):
        raise ValueError(name + " must be substantive text of at most 6000 characters")
    return value


def validate_envelope(value, packet):
    if not isinstance(value, dict) or set(value) != {"packet_id", "decision", "assessment"}:
        raise ValueError("envelope needs exactly packet_id, decision, assessment")
    if value["packet_id"] != packet["packet_id"]:
        raise ValueError("envelope must bind to the current public packet_id")
    decision = value["decision"]
    if not isinstance(decision, dict) or "packet_id" in decision:
        raise ValueError("decision is an object without its own packet_id")
    assessment = value["assessment"]
    required = {"execution_alternatives", "execution_status", "plan_status", "expected_positions",
                "basis", "alternatives", "diagnostic", "uncertainty_note"}
    if not isinstance(assessment, dict) or set(assessment) != required:
        raise ValueError("assessment fields must match the published schema")
    turns = assessment["execution_alternatives"]
    if (not isinstance(turns, list) or not turns or len(set(turns)) != len(turns)
            or any(type(t) is not int or t not in range(4) for t in turns)):
        raise ValueError("execution_alternatives must contain unique integer rotations 0..3")
    if assessment["execution_status"] not in ("uncertain", "working_assumption", "identified"):
        raise ValueError("invalid execution_status")
    if assessment["plan_status"] not in ("aligned", "stale", "uncertain"):
        raise ValueError("invalid plan_status")
    positions = assessment["expected_positions"]
    rows = packet["owned_map_model"]["grid"]
    if (not isinstance(positions, list) or not positions
            or any(not isinstance(p, list) or len(p) != 2 or
                   any(type(v) is not int for v in p) or
                   not 0 <= p[0] < len(rows[0]) or not 0 <= p[1] < len(rows) for p in positions)
            or len({tuple(p) for p in positions}) != len(positions)):
        raise ValueError("expected_positions must be unique in-bounds [x,y] pairs")
    basis = assessment["basis"]
    if not isinstance(basis, dict) or set(basis) != {"map_model_id", "execution_model_id", "plan_id"}:
        raise ValueError("basis needs map_model_id, execution_model_id, plan_id")
    for key, field, current in (
        ("map_model_id", "map_models", "owned_map_model"),
        ("execution_model_id", "execution_models", "owned_execution_model"),
    ):
        if basis[key] not in {m["id"] for m in packet[field]}:
            raise ValueError("basis refers to an unknown model")
    if basis["plan_id"] != packet["installed_route"]["id"]:
        raise ValueError("basis must name the currently installed plan")
    alternatives = assessment["alternatives"]
    if not isinstance(alternatives, list) or not alternatives:
        raise ValueError("alternatives requires at least one current hypothesis")
    identifiers = set()
    for hypothesis in alternatives:
        if not isinstance(hypothesis, dict) or set(hypothesis) != {"id", "claim", "evidence_ids", "refuting_observation"}:
            raise ValueError("each alternative needs id, claim, evidence_ids, refuting_observation")
        for key in ("id", "claim", "refuting_observation"):
            _text(hypothesis[key], "alternative " + key)
        if hypothesis["id"] in identifiers:
            raise ValueError("duplicate alternative id")
        identifiers.add(hypothesis["id"])
        ids = hypothesis["evidence_ids"]
        if (not isinstance(ids, list) or any(not isinstance(x, str) for x in ids)
                or len(set(ids)) != len(ids) or not set(ids) <= set(packet["available_evidence_ids"])):
            raise ValueError("alternative cites unavailable evidence")
    diagnostic = assessment["diagnostic"]
    if not isinstance(diagnostic, dict) or set(diagnostic) != {"informative", "expected_outcomes"}:
        raise ValueError("diagnostic needs informative and expected_outcomes")
    if type(diagnostic["informative"]) is not bool or not isinstance(diagnostic["expected_outcomes"], list):
        raise ValueError("invalid diagnostic measurement fields")
    for text in diagnostic["expected_outcomes"]:
        _text(text, "diagnostic expected outcome")
    _text(assessment["uncertainty_note"], "uncertainty_note")
    return copy.deepcopy(value)


def apply_envelope(state, arm, envelope):
    request = public_packet(state, arm)
    checked = validate_envelope(envelope, request)
    decision = {**checked["decision"], "packet_id": nav.packet(state)["packet_id"]}
    return nav.apply_decision(state, decision)


def _apply_raw(state, arm, raw):
    try:
        envelope = _parse_json(raw.decode("utf-8"))
        new, result = apply_envelope(state, arm, envelope)
        return new, {"accepted": True, "result": result}, envelope
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError) as error:
        return copy.deepcopy(state), {"accepted": False, "error": str(error)}, None


def _publish(session, state, arm, result=None):
    public = session / "public"
    request = public_packet(state, arm)
    write_json(public / "request.json", request)
    write_json(public / "observations.json", state["observations"])
    write_json(public / "episode.json", nav.public_episode(state))
    if result is not None:
        write_json(public / "last_result.json", result)
    # Evaluator truth is never included in command stdout or public artifacts.
    write_json(session / "private/evaluation.json", nav.summary(state, evaluator=True))
    return request


def start(session, condition, arm):
    frozen = verify_freeze()
    if not frozen["matched"]:
        raise ValueError("source differs from prospective freeze")
    session = Path(session)
    if session.exists():
        raise ValueError("session already exists; preserve existing evidence")
    state = seeded_state(condition)
    for name in ("public", "private", "responses", "transcript"):
        (session / name).mkdir(parents=True)
    metadata = {"condition": condition, "arm": arm, "seed_accepted_decisions": len(state["events"]),
                "seed_tick": state["clock"], "seed_diagnostics": state["diagnostic_used"],
                "seed_plans": state["plan_used"], "seed_revisions": state["revision_used"],
                "source_freeze_sha256": frozen["freeze_sha256"], "is_security_sandbox": False,
                "inference_tokens_measured": False, "pure_inference_latency_measured": False,
                "initial_state_sha256": digest(state), "created_at_unix": time.time()}
    write_json(session / "private/metadata.json", metadata)
    write_json(session / "private/initial_state.json", state)
    write_json(session / "private/state.json", state)
    write_json(session / "public/assessments.json", [])
    instructions = (ROOT / "docs/V013_CONTROLLER.txt").read_text(encoding="utf-8")
    instructions = instructions.replace("{ROOT}", str(ROOT)).replace("{SESSION}", str(session))
    (session / "public/CONTROLLER.txt").write_text(instructions, encoding="utf-8")
    request = _publish(session, state, arm)
    return {"session": str(session), "public_request": str(session / "public/request.json"),
            "done": request["done"]}


def initialize_study():
    if (STUDY_ROOT / "study.json").exists():
        raise ValueError("study already initialized")
    records = []
    for condition in CONDITIONS:
        for arm in ARMS:
            identifier = hashlib.sha256(("navigation-v013/" + condition + "/" + arm).encode()).hexdigest()[:10]
            session = STUDY_ROOT / ("session-" + identifier)
            start(session, condition, arm)
            records.append({"condition": condition, "arm": arm, "session": str(session.relative_to(ROOT))})
    manifest = {"study": "navigation-v0.13", "sessions": records,
                "source_freeze_sha256": verify_freeze()["freeze_sha256"],
                "one_fresh_context_per_session": True,
                "planned_population": "Twelve live pilot trajectories, six conditions by two views; no reliability-rate inference.",
                "trapped_twin": "Counterfactual replay only, not additional LLM trials"}
    write_json(STUDY_ROOT / "study.json", manifest)
    return manifest


def step(session, response, *, provider="chatgpt_fresh_controller"):
    frozen = verify_freeze()
    if not frozen["matched"]:
        raise ValueError("source changed since freeze; do not continue the trial")
    session = Path(session)
    metadata = read_json(session / "private/metadata.json")
    if metadata["source_freeze_sha256"] != frozen["freeze_sha256"]:
        raise ValueError("session source identity differs")
    state = read_json(session / "private/state.json")
    request = public_packet(state, metadata["arm"])
    if request["done"]:
        raise ValueError("episode already ended")
    number = len(list((session / "transcript").glob("attempt-*")))
    if number >= MAX_ATTEMPTS:
        raise ValueError("predeclared attempt limit reached; preserve the unfinished trial")
    raw = Path(response).read_bytes()
    attempt = session / "transcript" / f"attempt-{number:03d}"
    attempt.mkdir()
    write_json(attempt / "request.json", request)
    (attempt / "response.txt").write_bytes(raw)
    new, result, envelope = _apply_raw(state, metadata["arm"], raw)
    if envelope is not None:
        write_json(attempt / "envelope.json", envelope)
        assessments = read_json(session / "public/assessments.json")
        assessments.append({"attempt": number, "before_tick": state["clock"],
                            "before_decision": state["decision_index"],
                            "assessment": envelope["assessment"]})
        write_json(session / "public/assessments.json", assessments)
    write_json(attempt / "result.json", result)
    write_json(attempt / "metadata.json", {
        "provider": provider, "request_sha256": digest(request),
        "response_sha256": hashlib.sha256(raw).hexdigest(),
        "pre_state_sha256": digest(state), "post_state_sha256": digest(new),
        "post_episode_sha256": digest(nav.public_episode(new)),
        "accepted": result["accepted"], "recorded_at_unix": time.time(),
        "tokens": None, "pure_inference_latency_seconds": None,
    })
    write_json(session / "private/state.json", new)
    current = _publish(session, new, metadata["arm"], result)
    return {"accepted": result["accepted"], "done": current["done"], "error": result.get("error"),
            "public_request": str(session / "public/request.json"), "summary": nav.summary(new)}


def replay(session, *, twin=False):
    session = Path(session)
    metadata = read_json(session / "private/metadata.json")
    state = read_json(session / "private/initial_state.json")
    if twin:
        if metadata["condition"] != "trapped":
            raise ValueError("only trapped episodes have a declared twin")
        state = seeded_state("trapped", twin=True)
    mismatches, accepted, rejected, assessments = [], 0, 0, []
    if not twin and digest(state) != metadata["initial_state_sha256"]:
        mismatches.append("initial_state_identity")
    if not twin and state != seeded_state(metadata["condition"]):
        mismatches.append("initial_state_fixture")
    instructions = (ROOT / "docs/V013_CONTROLLER.txt").read_text(encoding="utf-8")
    instructions = instructions.replace("{ROOT}", str(ROOT)).replace("{SESSION}", str(session))
    if instructions != (session / "public/CONTROLLER.txt").read_text(encoding="utf-8"):
        mismatches.append("controller_instructions")
    final_result = None
    for attempt in sorted((session / "transcript").glob("attempt-*")):
        request = public_packet(state, metadata["arm"])
        saved = read_json(attempt / "metadata.json")
        raw = (attempt / "response.txt").read_bytes()
        if request != read_json(attempt / "request.json") or digest(request) != saved["request_sha256"]:
            mismatches.append(attempt.name + ":request")
        if hashlib.sha256(raw).hexdigest() != saved["response_sha256"]:
            mismatches.append(attempt.name + ":response_hash")
        if not twin and digest(state) != saved["pre_state_sha256"]:
            mismatches.append(attempt.name + ":pre_state")
        before_tick, before_decision = state["clock"], state["decision_index"]
        state, result, envelope = _apply_raw(state, metadata["arm"], raw)
        final_result = result
        if result != read_json(attempt / "result.json"):
            mismatches.append(attempt.name + ":result")
        if result["accepted"] != saved["accepted"]:
            mismatches.append(attempt.name + ":accepted")
        if envelope is not None:
            if envelope != read_json(attempt / "envelope.json"):
                mismatches.append(attempt.name + ":envelope")
            assessments.append({"attempt": int(attempt.name.split("-")[1]), "before_tick": before_tick,
                                "before_decision": before_decision, "assessment": envelope["assessment"]})
        if digest(nav.public_episode(state)) != saved["post_episode_sha256"]:
            mismatches.append(attempt.name + ":episode")
        if not twin and digest(state) != saved["post_state_sha256"]:
            mismatches.append(attempt.name + ":post_state")
        accepted += int(result["accepted"])
        rejected += int(not result["accepted"])
    if public_packet(state, metadata["arm"]) != read_json(session / "public/request.json"):
        mismatches.append("final_request")
    if nav.public_episode(state) != read_json(session / "public/episode.json"):
        mismatches.append("final_episode")
    if state["observations"] != read_json(session / "public/observations.json"):
        mismatches.append("final_observations")
    if assessments != read_json(session / "public/assessments.json"):
        mismatches.append("final_assessments")
    if final_result is not None and final_result != read_json(session / "public/last_result.json"):
        mismatches.append("final_result")
    if not twin:
        if state != read_json(session / "private/state.json"):
            mismatches.append("final_state")
        if nav.summary(state, evaluator=True) != read_json(session / "private/evaluation.json"):
            mismatches.append("final_evaluation")
    return {"matched": not mismatches, "mismatches": mismatches,
            "accepted_decisions": accepted, "rejected_decisions": rejected,
            "fresh_llm_inference": False, "counterfactual_twin": twin,
            "episode_sha256": digest(nav.public_episode(state)),
            "source_freeze": verify_freeze()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    commands.add_parser("freeze")
    commands.add_parser("verify")
    commands.add_parser("initialize")
    run = commands.add_parser("step")
    run.add_argument("--session", required=True, type=Path)
    run.add_argument("--response", required=True, type=Path)
    run.add_argument("--provider", default="chatgpt_fresh_controller")
    again = commands.add_parser("replay")
    again.add_argument("--session", required=True, type=Path)
    again.add_argument("--twin", action="store_true")
    args = parser.parse_args()
    if args.operation == "freeze": result = freeze()
    elif args.operation == "verify": result = verify_freeze()
    elif args.operation == "initialize": result = initialize_study()
    elif args.operation == "step": result = step(args.session, args.response, provider=args.provider)
    else: result = replay(args.session, twin=args.twin)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
