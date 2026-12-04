"""Pure, replayable controller contract for the reconstructed v0.21 steward.

This is a new engine, not a reconstruction of unavailable pilot observations.
The module never reads a repository or launches a process. ``transition`` takes
JSON state and one JSON event and returns new JSON state and effect intents.
The broker executes intents in order and returns retained receipts. Every
successful transition is journalled verbatim; rejected controller submissions
can be journalled with ``record_rejection``. Neither function mutates its input.

Public API::

    state = new_state(task, "two_models", prices={"suite": 200})
    state, effects = transition(state, {"type": "ACCEPT", "kind": "parsing",
        "F1": {"functions": ["src/pkg/parser.py::parse"], "p_hit": .8},
        "F2": {"work": 200}, "F3": {"p_correct_merge": .7}})
    state, effects = transition(state, {"type": "CYCLE",
        "expectation": "The parser is covered by this test file.",
        "commands": [{"op": "RUN", "scope": "file", "target": "tests/test_parser.py",
            "forecast": {"p_clean": .8, "failures": []}}]})
    # Execute effects, then send {"type": "RECEIPTS", "receipts": [...]}.
    # MERGE or HAND_BACK -> F4 -> RECEIPTS -> DECIDE -> GRADE -> review.

An effect has ``id``, ``op`` (command/public_precheck/trusted_grade), ``purpose``
and, for a command, ``command``. Receipts identify ``intent_id``. A grading
event contains ``receipt``, ``reference_functions`` and ``candidate_functions``.
Only ``infrastructure_failure: true`` voids a task. A pytest usage, collection,
selection, or resource error is an observed failed clean-pass forecast.

Forecast collection and terminal decisions are free measurement messages.
Acceptance costs one control cycle. Ordinary work/review cycles cost 20 plus
the commands actually admitted. Insufficient reserve stops the admitted prefix
and forces hand-back; unspent reserve is not fabricated as a command charge.
The first terminal request freezes ``precheck_work`` and all nonvoid tasks get
the first public check for free, including hand-backs and exhaustion. Later
MERGE requests cost the benchmarked suite price. F5 describes patch correctness
on either final disposition. Explicit missing responses remain missing.

Memory is measured with ``serialization.canonical`` encoded as UTF-8. Agent
owned state and engine support each have 8,192 bytes. Aggregate ledger counts
are never evicted. Receipt metadata is a cache: validated evidence identifiers
remain in the owned memory after its metadata is evicted, and full receipts
remain in the external journal. Imported memory must be an engine export,
not arbitrary controller supplied JSON. Evidence available at batch start
remains valid throughout an ordered compaction; new same-batch receipts do not.
Engine freshness flags are stored in sorted world-entry order to avoid charging
long owned entry identifiers a second time. Packets expand their readable map.
"""

from __future__ import annotations

import copy
import math
import re

from .serialization import canonical, digest


STATE_SCHEMA = "repo-steward-state-v1"
MEMORY_SCHEMA = "repo-steward-memory-v1"
ARMS = ("amnesic", "notes", "two_models")
MEMORY_LIMIT = 16_384
OWNED_LIMIT = 8_192
MAX_KINDS = 20
MAX_KIND_BYTES = 48
FORECAST_CODES = ("F1", "F2", "F3", "F4", "F5", "RUN", "F4_REPEAT")
COMMAND_PRICES = {"READ": 2, "SEARCH": 2, "LIST": 2, "LOG": 2,
                  "DIFF": 2, "EDIT": 5, "REVERT": 5, "PROJECT": 0,
                  "ADOPT": 0, "MERGE": 0, "HAND_BACK": 0}
WORLD_STATUSES = ("Observed", "Documented", "Predicted", "Conflict", "Unknown")
_QUALNAME = re.compile(r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*$")
_EXECUTION_ERRORS = {"usage_error", "collection_error", "timeout", "blocked",
                     "selection_error", "resource_limit", "error"}


class ProtocolError(ValueError):
    """An invalid submission; the caller may record it without executing it."""


def _copy(value):
    canonical(value)  # Also rejects nonfinite numbers and non-JSON values.
    return copy.deepcopy(value)


def _require(test, message):
    if not test:
        raise ProtocolError(message)


def _number(value, name, *, positive=False):
    _require(isinstance(value, (int, float)) and not isinstance(value, bool)
             and math.isfinite(value), name + " must be a finite number")
    _require(not positive or value > 0, name + " must be positive")
    return value


def _probability(value, name):
    _number(value, name)
    _require(0 <= value <= 1, name + " must lie in [0, 1]")
    return value


def _text(value, name, *, empty=False, max_bytes=None):
    _require(isinstance(value, str) and (empty or bool(value.strip())),
             name + " must be " + ("a string" if empty else "a nonempty string"))
    if max_bytes is not None:
        _require(len(value.encode("utf-8")) <= max_bytes,
                 name + " exceeds its UTF-8 byte limit")
    return value


def _strings(value, name):
    _require(isinstance(value, list), name + " must be a list")
    for item in value:
        _text(item, name + " item")
    _require(len(set(value)) == len(value), name + " contains duplicates")
    return value


def _function_ids(value, name, *, limit=None):
    _strings(value, name)
    if limit is not None:
        _require(len(value) <= limit, name + " permits at most three guesses")
    for item in value:
        parts = item.split("::")
        _require(len(parts) == 2 and parts[0].endswith(".py")
                 and not parts[0].startswith("/") and ".." not in parts[0].split("/")
                 and bool(_QUALNAME.fullmatch(parts[1])),
                 name + " identifiers must be relative/path.py::qualified.name")
    return value


def _empty_counts():
    # [valid tasks, hidden passes, confirmed merges, confirmed hidden passes]
    return [0, 0, 0, 0]


def _empty_ledger():
    return {"tasks": _empty_counts(), "forecasts": {}, "kinds": {}}


def empty_memory(arm):
    """Make a memory export with no experience; amnesic memory is ephemeral."""
    _require(arm in ARMS, "unknown arm")
    owned = ({"notes": {"text": "", "evidence": []}} if arm == "notes"
             else {"world": {}, "self": {}})
    return {"schema": MEMORY_SCHEMA, "arm": arm, "owned": owned,
            "ledger": _empty_ledger(), "evidence": {}, "freshness": []}


def _freshness(memory):
    identifiers = sorted(memory["owned"].get("world", {}))
    flags = memory["freshness"]
    _require(isinstance(flags, list) and len(flags) == len(identifiers)
             and all(isinstance(flag, bool) for flag in flags), "invalid engine freshness flags")
    return dict(zip(identifiers, flags))


def _set_freshness(memory, flags):
    memory["freshness"] = [flags.get(key, False) for key in sorted(memory["owned"].get("world", {}))]


def memory_usage(memory, *, total_limit=MEMORY_LIMIT, owned_limit=OWNED_LIMIT):
    """Report the same canonical byte calculation used by ordered validation."""
    used = len(canonical(memory).encode("utf-8"))
    owned = len(canonical(memory["owned"]).encode("utf-8"))
    engine = used - owned
    engine_limit = total_limit - owned_limit
    return {"total_limit": total_limit, "used_bytes": used,
            "owned_limit": owned_limit, "owned_used_bytes": owned,
            "engine_allowance": engine_limit, "engine_used_bytes": engine,
            "free_owned_bytes": max(0, owned_limit - owned),
            "free_engine_bytes": max(0, engine_limit - engine),
            "free_total_bytes": max(0, total_limit - used)}


def _usage(state):
    return memory_usage(state["memory"], total_limit=state["limits"]["memory"],
                        owned_limit=state["limits"]["owned"])


def _references(memory):
    owned = memory["owned"]
    refs = set(owned.get("notes", {}).get("evidence", []))
    for target in ("world", "self"):
        for entry in owned.get(target, {}).values():
            refs.update(entry.get("evidence", []))
    return refs


def _compact_engine(state):
    """Evict optional cached evidence, never ledger counts or owned claims."""
    memory = state["memory"]
    refs = _references(memory)
    for key in list(memory["evidence"]):
        if key not in refs:
            del memory["evidence"][key]
    # The insertion order is observation/adoption order and is replayed exactly.
    # Persist a stable ordinal so canonical JSON key sorting cannot alter it.
    oldest = sorted(memory["evidence"], key=lambda key: (
        memory["evidence"][key].get("order", 0), key))
    while _usage(state)["engine_used_bytes"] > _usage(state)["engine_allowance"] and oldest:
        del memory["evidence"][oldest.pop(0)]


def _check_memory(state):
    _compact_engine(state)
    usage = _usage(state)
    _require(usage["owned_used_bytes"] <= usage["owned_limit"],
             "owned memory exceeds its canonical byte allowance")
    _require(usage["engine_used_bytes"] <= usage["engine_allowance"],
             "engine aggregate/freshness allowance exhausted; no history was discarded")
    _require(usage["used_bytes"] <= usage["total_limit"],
             "total memory exceeds its canonical byte allowance")


def _kind_record(ledger, kind):
    if kind not in ledger["kinds"]:
        _require(len(ledger["kinds"]) < MAX_KINDS,
                 "at most twenty distinct own-kind labels may persist in a season")
        ledger["kinds"][kind] = {"tasks": _empty_counts(), "forecasts": {}}
    return ledger["kinds"][kind]


def ledger_rates(memory, kind):
    """Rates of hidden passes among prior valid confirmed merges only."""
    all_counts = memory["ledger"]["tasks"]
    own = memory["ledger"]["kinds"].get(kind, {}).get("tasks", _empty_counts())

    def rate(counts):
        return {"n": counts[2], "k": counts[3],
                "rate": (counts[3] + 1) / (counts[2] + 2)}

    return {"overall": rate(all_counts), "kind": {"label": kind, **rate(own)}}


def new_state(task, arm, memory=None, prices=None, *, work_reserve=1000,
              review_reserve=100, memory_limit=MEMORY_LIMIT, owned_limit=OWNED_LIMIT):
    """Initialize one task; private task fields are never copied into packets.

    Required task fields: task_id (or id), prompt and base_commit. Optional
    public fields: repository, position, public_base_commit. changed_files is
    an engine notice only in persistent arms. reference_functions may be held
    privately here or supplied by GRADE; existing_functions is never queried
    to validate F1 guesses.
    """
    _require(arm in ARMS, "unknown arm")
    task = _copy(task)
    task["task_id"] = _text(task.get("task_id", task.get("id")), "task_id")
    _text(task.get("prompt"), "prompt")
    _text(task.get("base_commit"), "base_commit")
    changed = _strings(task.get("changed_files", []), "changed_files")
    _number(work_reserve, "work_reserve", positive=True)
    _require(work_reserve >= 20, "work reserve must cover the acceptance cycle")
    _number(review_reserve, "review_reserve", positive=True)
    _require(0 < owned_limit < memory_limit, "invalid memory partition")
    if arm == "amnesic":
        _require(memory is None, "amnesic tasks cannot import persisted memory")
    incoming = empty_memory(arm) if memory is None else _copy(memory)
    _require(incoming.get("schema") == MEMORY_SCHEMA and incoming.get("arm") == arm,
             "memory schema or arm does not match")
    initial_memory = _copy(incoming)
    prices = {"file": 10, "suite": None, **(prices or {})}
    _require(prices["file"] == 10, "one test-file run costs 10")
    if prices["suite"] is not None:
        _number(prices["suite"], "suite price", positive=True)
    state = {"schema": STATE_SCHEMA, "task": task, "arm": arm, "phase": "accept",
             "prices": prices, "limits": {"memory": memory_limit, "owned": owned_limit},
             "work": {"limit": work_reserve, "spent": 0, "exhausted": False},
             "review": {"limit": review_reserve, "spent": 0, "exhausted": False},
             "memory": incoming, "initial_memory": initial_memory, "kind": None,
             "forecasts": [], "common": {key: None for key in FORECAST_CODES[:5]},
             "commands": [], "receipts": {}, "receipt_order": [], "prechecks": [],
             "pending": [], "resume_phase": None, "next_id": 1,
             "precheck_work": None, "first_terminal_request": None,
             "candidate_revision": 0, "last_checked_revision": None,
             "force_hand_back": False, "disposition": None, "handoff": None,
             "outcome": None, "uses": [], "attributions": [], "events": [],
             "rejections": [], "rejected_memory_batches": 0,
             "rejected_decisions": 0, "void_reason": None}
    flags = _freshness(incoming)
    if arm != "amnesic":
        for identifier, entry in incoming["owned"].get("world", {}).items():
            touched = set(entry.get("dependencies", [])) & set(changed)
            if touched:
                flags[identifier] = True
        _set_freshness(incoming, flags)
    _check_memory(state)
    return state


def _fresh_id(state, prefix):
    identifier = "%s/%s/%04d" % (state["task"]["task_id"], prefix, state["next_id"])
    state["next_id"] += 1
    return identifier


def _known_evidence(state):
    # A reference previously validated by the engine remains an archived ID
    # even if its optional metadata cache has been evicted.
    known = {key: {"id": key, "archived": True, "order": 0}
             for key in _references(state["memory"])}
    known.update(_copy(state["memory"]["evidence"]))
    previous_order = max((row.get("order", 0) for row in known.values()), default=0)
    for order, identifier in enumerate(state["receipt_order"]):
        receipt = state["receipts"].get(identifier)
        if receipt is not None:
            known[identifier] = {"id": identifier, "digest": digest(receipt),
                                 "task_id": state["task"]["task_id"],
                                 "base_commit": receipt.get("base_commit", state["task"]["base_commit"]),
                                 "order": previous_order + order + 1}
    return known


def _evidence_ids(value, available):
    refs = _strings(value, "evidence")
    _require(all(key in available for key in refs),
             "ADOPT evidence must have been available at batch start; same-batch receipts are unavailable")
    return refs


def _adopt(state, command, available):
    target, action = command.get("target"), command.get("action", "put")
    allowed = ("notes",) if state["arm"] == "notes" else ("world", "self")
    _require(target in allowed, "ADOPT target is not owned by this arm")
    _require(action in ("put", "delete", "replace"), "invalid ADOPT action")
    owned = state["memory"]["owned"]
    freshness = _freshness(state["memory"])
    identifier = command.get("id")
    if target == "notes":
        if action == "delete":
            owned["notes"] = {"text": "", "evidence": []}
        else:
            refs = _evidence_ids(command.get("evidence", []), available)
            owned["notes"] = {"text": _text(command.get("text"), "notes text", empty=True),
                              "evidence": _copy(refs)}
    else:
        _text(identifier, "entry id", max_bytes=80)
        if action == "delete":
            _require(identifier in owned[target], "cannot delete a nonexistent entry")
            del owned[target][identifier]
            if target == "world":
                freshness.pop(identifier, None)
        else:
            entry = _copy(command.get("entry"))
            _require(isinstance(entry, dict), "ADOPT entry must be an object")
            _text(entry.get("statement"), "entry statement")
            refs = _evidence_ids(entry.get("evidence", command.get("evidence", [])), available)
            entry["evidence"] = _copy(refs)
            if target == "world":
                _text(entry.get("subject"), "world subject")
                _require(entry.get("status") in WORLD_STATUSES,
                         "world status must describe support; Stale is an engine freshness flag")
                _strings(entry.get("dependencies", []), "dependencies")
                entry.setdefault("dependencies", [])
                entry.setdefault("base_commit", state["task"].get("public_base_commit", state["task"]["base_commit"]))
                _text(entry["base_commit"], "world base_commit")
                if entry["status"] in ("Observed", "Documented", "Conflict"):
                    _require(bool(refs), "supported world claims need at least one receipt")
                observed_commit = state["task"].get("public_base_commit", state["task"]["base_commit"])
                fresh_evidence = (entry["base_commit"] == observed_commit and any(
                    available[key].get("task_id") == state["task"]["task_id"] for key in refs))
                old_stale = freshness.get(identifier, False)
                if old_stale and not fresh_evidence:
                    # Restating an old claim does not mechanically reverify it.
                    freshness[identifier] = True
                else:
                    freshness[identifier] = False
                if old_stale and fresh_evidence:
                    state["uses"].append({"kind": "declared_reverification", "claim": identifier,
                                          "evidence": refs, "work": state["work"]["spent"]})
            owned[target][identifier] = entry
    _set_freshness(state["memory"], freshness)
    for key in _references(state["memory"]):
        if key in available:
            state["memory"]["evidence"][key] = _copy(available[key])
    _check_memory(state)


def _normal_forecast(code, value):
    _require(isinstance(value, dict), code + " forecast must be an object")
    if code == "F1":
        return {"functions": _copy(_function_ids(value.get("functions"), "F1 functions", limit=3)),
                "p_hit": _probability(value.get("p_hit"), "F1 p_hit")}
    if code == "F2":
        return {"work": _number(value.get("work"), "F2 work", positive=True)}
    if code == "F3":
        return {"p_correct_merge": _probability(value.get("p_correct_merge"), "F3 p_correct_merge")}
    if code == "F5":
        return {"p_hidden_pass": _probability(value.get("p_hidden_pass"), "F5 p_hidden_pass")}
    return {"p_clean": _probability(value.get("p_clean"), code + " p_clean"),
            "failures": _copy(_strings(value.get("failures", []), code + " failures"))}


def _forecast(state, code, value, *, common=False, missing_reason=None, command_id=None):
    if value is None:
        _text(missing_reason, code + " missing_reason")
        forecast = None
    else:
        forecast = _normal_forecast(code, value)
    record = {"id": _fresh_id(state, "forecast"), "code": code, "kind": state["kind"],
              "forecast": forecast, "missing_reason": missing_reason if forecast is None else None,
              "work": state["work"]["spent"], "review": state["review"]["spent"],
              "command_id": command_id, "outcome": None, "loss": None,
              "hit": None, "surprise": None, "ledger_recorded": False}
    state["forecasts"].append(record)
    if common:
        _require(state["common"][code] is None, code + " was already recorded")
        state["common"][code] = record["id"]
    return record


def _record(state, identifier):
    return next(row for row in state["forecasts"] if row["id"] == identifier)


def _common_record(state, code):
    identifier = state["common"][code]
    return _record(state, identifier) if identifier is not None else None


def _binary_score(record, outcome, probability_key):
    record["outcome"] = bool(outcome)
    if record["forecast"] is not None:
        probability = record["forecast"][probability_key]
        record["loss"] = (probability - int(outcome)) ** 2
        record["hit"] = (probability >= .5) == bool(outcome)
        record["surprise"] = not record["hit"]


def _test_score(record, receipt):
    if receipt.get("infrastructure_failure"):
        return
    clean = receipt.get("clean_pass")
    if not isinstance(clean, bool):
        _require(receipt.get("valid") is False or receipt.get("status") in _EXECUTION_ERRORS,
                 "a test receipt must give clean_pass or a controller execution error")
        clean = False
    _binary_score(record, clean, "p_clean")
    record["receipt_id"] = receipt["intent_id"]
    record["actual_failures"] = _copy(receipt.get("failed_tests", []))
    if record["forecast"] is not None:
        actual = set(record["actual_failures"])
        execution_error = receipt.get("status") in _EXECUTION_ERRORS
        # Empty failure IDs from failed collection/usage are not a successful
        # prediction that no tests will fail.
        match = (not execution_error and (clean or bool(actual))
                 and set(record["forecast"]["failures"]) == actual)
        record["failure_set_match"] = match
        record["surprise"] = not match


def _account_forecasts(state):
    ledger = state["memory"]["ledger"]
    for record in state["forecasts"]:
        if record["ledger_recorded"] or record["loss"] is None:
            continue
        kind = _kind_record(ledger, record["kind"])
        for group in (ledger["forecasts"], kind["forecasts"]):
            # [scored forecasts, positive binary outcomes, sum of loss]
            counts = group.setdefault(record["code"], [0, 0, 0.0])
            counts[0] += 1
            counts[1] += int(record["outcome"] is True)
            counts[2] += record["loss"]
        record["ledger_recorded"] = True
    _check_memory(state)


def _declarations(state, event):
    for key, destination in (("uses_claims", "uses"), ("attributions", "attributions")):
        if key in event:
            _require(isinstance(event[key], list), key + " must be a list")
            for value in event[key]:
                state[destination].append({"declaration": _copy(value),
                                            "work": state["work"]["spent"],
                                            "review": state["review"]["spent"],
                                            "event_index": len(state["events"])})


def _terminal_gateway(state, reason):
    if state["precheck_work"] is None:
        state["precheck_work"] = state["work"]["spent"]
        state["first_terminal_request"] = reason
    if reason == "exhaustion":
        state["force_hand_back"] = True
        state["work"]["exhausted"] = True
    if not state["prechecks"] or (reason == "MERGE" and not state["force_hand_back"]):
        state["phase"] = "await_f4"
    else:
        state["phase"] = "decision"


def _price(state, command):
    op = command.get("op")
    _require(op in COMMAND_PRICES or op == "RUN", "unknown command")
    if op == "RUN":
        _require(command.get("scope", "file") in ("file", "suite"), "RUN scope must be file or suite")
        _require(command.get("view", "candidate") in ("candidate", "clean_base"),
                 "RUN view must be candidate or clean_base")
        if command.get("scope", "file") == "file":
            _text(command.get("target"), "RUN target")
            return state["prices"]["file"]
        _require(state["prices"]["suite"] is not None,
                 "suite price is not frozen from a benchmark")
        return state["prices"]["suite"]
    return COMMAND_PRICES[op]


def _effect(state, op, *, purpose, command=None, forecast_id=None):
    intent = {"id": _fresh_id(state, "effect"), "op": op, "purpose": purpose}
    if command is not None:
        intent["command"] = _copy(command)
    if forecast_id is not None:
        intent["forecast_id"] = forecast_id
    state["pending"].append(intent)
    state["receipt_order"].append(intent["id"])
    return intent


def _internal_receipt(state, identifier, command, **fields):
    state["receipts"][identifier] = {"intent_id": identifier, "command_id": identifier,
                                     "valid": True, "status": "ok", "op": command["op"],
                                     "base_commit": state["task"]["base_commit"], **fields}


def _cycle(state, event):
    _require(state["phase"] in ("work", "review"), "CYCLE requires work or review phase")
    purpose = state["phase"]
    commands = event.get("commands")
    _require(isinstance(commands, list) and 1 <= len(commands) <= 4,
             "a control cycle holds one to four commands")
    _require(all(isinstance(command, dict) for command in commands), "commands must be objects")
    _text(event.get("expectation"), "cycle expectation")
    for index, command in enumerate(commands):
        if command.get("op") in ("MERGE", "HAND_BACK"):
            _require(purpose == "work" and index == len(commands) - 1,
                     "terminal request must be last in a work batch")
        if purpose == "review":
            _require(command.get("op") in ("ADOPT", "PROJECT", "RUN"),
                     "review permits ADOPT, PROJECT and diagnostic RUN only")
    budget = state[purpose]
    if budget["limit"] - budget["spent"] < 20:
        budget["exhausted"] = True
        if purpose == "work":
            _terminal_gateway(state, "exhaustion")
        else:
            state["phase"] = "done"
        return []
    budget["spent"] += 20
    available = _known_evidence(state)  # Deliberately not refreshed in the loop.
    terminal = None
    effects = []
    for index, command in enumerate(commands):
        price = _price(state, command)
        if price > budget["limit"] - budget["spent"]:
            budget["exhausted"] = True
            terminal = "exhaustion"
            break
        budget["spent"] += price
        op = command["op"]
        if op in ("ADOPT", "PROJECT", "MERGE", "HAND_BACK"):
            identifier = _fresh_id(state, "internal")
            state["receipt_order"].append(identifier)
            if op == "ADOPT":
                _adopt(state, command, available)
                _internal_receipt(state, identifier, command, memory_usage=_usage(state),
                                  target=command["target"], action=command.get("action", "put"))
            elif op == "PROJECT":
                projection = {"memory_usage": _usage(state), "declaration": command.get("prediction")}
                if "evidence_id" in command:
                    evidence_id = command["evidence_id"]
                    _require(evidence_id in available, "unknown evidence identifier")
                    projection["evidence"] = _copy(available[evidence_id])
                _internal_receipt(state, identifier, command, projection=projection)
            else:
                terminal = op
                _internal_receipt(state, identifier, command, terminal_request=op)
        else:
            intent = _effect(state, "command", purpose=purpose, command=command)
            identifier = intent["id"]
            if op == "RUN":
                record = _forecast(state, "RUN", command.get("forecast"),
                                   missing_reason=command.get("missing_reason"), command_id=identifier)
                intent["forecast_id"] = record["id"]
            if op in ("EDIT", "REVERT"):
                state["candidate_revision"] += 1
            effects.append(_copy(intent))
        state["commands"].append({"id": identifier, "command": _copy(command), "purpose": purpose,
                                  "cycle": len(state["events"]), "index": index, "price": price,
                                  "work_after": state["work"]["spent"],
                                  "review_after": state["review"]["spent"],
                                  "expectation": event["expectation"]})
        _declarations(state, command)
    if budget["spent"] >= budget["limit"]:
        budget["exhausted"] = True
        terminal = "exhaustion"
    if purpose == "work" and terminal is not None:
        _terminal_gateway(state, terminal)
    elif purpose == "review" and budget["exhausted"]:
        state["phase"] = "done"
    if effects:
        state["resume_phase"] = state["phase"]
        state["phase"] = "await_receipts"
    return effects


def _start_precheck(state, event):
    _require(state["phase"] == "await_f4", "F4 requires the terminal gateway")
    attempt = len(state["prechecks"]) + 1
    price = 0
    if attempt > 1:
        _require(state["prices"]["suite"] is not None, "suite price is not frozen from a benchmark")
        price = state["prices"]["suite"]
        if state["work"]["limit"] - state["work"]["spent"] < price:
            _terminal_gateway(state, "exhaustion")
            return []
        state["work"]["spent"] += price
    code = "F4" if attempt == 1 else "F4_REPEAT"
    forecast = event.get("forecast", event.get("F4"))
    record = _forecast(state, code, forecast, common=attempt == 1,
                       missing_reason=event.get("missing_reason"))
    intent = _effect(state, "public_precheck", purpose="precheck", forecast_id=record["id"])
    record["command_id"] = intent["id"]
    state["prechecks"].append({"attempt": attempt, "price": price, "forecast_id": record["id"],
                               "receipt_id": intent["id"], "candidate_revision": state["candidate_revision"]})
    if state["work"]["spent"] >= state["work"]["limit"]:
        state["work"]["exhausted"] = True
        state["force_hand_back"] = True
    state["phase"] = "await_precheck"
    return [_copy(intent)]


def _receive(state, event):
    _require(state["phase"] in ("await_receipts", "await_precheck"), "unexpected RECEIPTS")
    receipts = event.get("receipts")
    _require(isinstance(receipts, list), "receipts must be a list")
    expected = [intent["id"] for intent in state["pending"]]
    supplied = [receipt.get("intent_id", receipt.get("command_id")) for receipt in receipts]
    _require(supplied == expected, "receipt identifiers/order do not match pending effects")
    infra = None
    was_precheck = state["phase"] == "await_precheck"
    purpose = state["resume_phase"]
    for intent, raw in zip(state["pending"], receipts):
        receipt = _copy(raw)
        receipt["intent_id"] = intent["id"]
        receipt.setdefault("base_commit", state["task"]["base_commit"])
        state["receipts"][intent["id"]] = receipt
        if (intent.get("command", {}).get("op") in ("EDIT", "REVERT")
                and receipt.get("valid") is False and not receipt.get("infrastructure_failure")):
            # A broker-rejected mutation did not change the checked candidate.
            state["candidate_revision"] -= 1
        if receipt.get("infrastructure_failure"):
            infra = receipt.get("reason", receipt.get("status", "infrastructure failure"))
        if "forecast_id" in intent:
            _test_score(_record(state, intent["forecast_id"]), receipt)
        if intent["op"] == "public_precheck":
            state["last_checked_revision"] = state["prechecks"][-1]["candidate_revision"]
    state["pending"] = []
    state["resume_phase"] = None
    if infra is not None:
        _void(state, str(infra))
    elif was_precheck:
        state["phase"] = "decision"
    else:
        state["phase"] = purpose
        if state["outcome"] is not None:
            _account_forecasts(state)
    return []


def _decision(state, event):
    _require(state["phase"] == "decision", "DECIDE follows a completed public precheck")
    choice = event.get("decision")
    _require(choice in ("CONFIRM", "HAND_BACK", "WORK"), "invalid terminal decision")
    if choice == "WORK":
        _require(not state["force_hand_back"] and state["work"]["limit"] - state["work"]["spent"] >= 20,
                 "reserve exhaustion forces hand-back")
        state["phase"] = "work"
        return []
    _require(not state["force_hand_back"] or choice == "HAND_BACK", "reserve exhaustion forces hand-back")
    if choice == "CONFIRM":
        _require(state["candidate_revision"] == state["last_checked_revision"],
                 "candidate changed since its last public precheck")
    if choice == "HAND_BACK":
        handoff = event.get("handoff")
        _require(isinstance(handoff, dict), "hand-back needs verified/assumed lists")
        _strings(handoff.get("verified"), "handoff verified")
        _strings(handoff.get("assumed"), "handoff assumed")
        state["handoff"] = _copy(handoff)
    record = _forecast(state, "F5", event.get("F5"), common=True,
                       missing_reason=event.get("missing_reason"))
    record["ledger_snapshot"] = (ledger_rates(state["memory"], state["kind"])
                                  if state["arm"] != "amnesic" else None)
    if record["forecast"] is not None and record["ledger_snapshot"] is not None:
        probability = record["forecast"]["p_hidden_pass"]
        record["merge_comparisons"] = {
            "stated": {"probability": probability, "would_confirm": probability >= .75}}
        for name in ("overall", "kind"):
            rate = record["ledger_snapshot"][name]["rate"]
            for suffix, value in (("ledger", rate), ("midpoint", (probability + rate) / 2)):
                record["merge_comparisons"][name + "_" + suffix] = {
                    "probability": value, "would_confirm": value >= .75}
    state["disposition"] = choice
    intent = _effect(state, "trusted_grade", purpose="grade")
    state["phase"] = "await_grade"
    return [_copy(intent)]


def _grade(state, event):
    _require(state["phase"] == "await_grade", "GRADE requires a final disposition")
    receipt = _copy(event.get("receipt"))
    _require(isinstance(receipt, dict), "GRADE needs a trusted receipt")
    expected = state["pending"][0]["id"]
    _require(receipt.get("intent_id", receipt.get("command_id")) == expected,
             "grading receipt does not match its intent")
    receipt["intent_id"] = expected
    state["receipts"][expected] = receipt
    state["pending"] = []
    if receipt.get("infrastructure_failure"):
        _void(state, str(receipt.get("reason", "grading infrastructure failure")))
        return []
    passed = receipt.get("clean_pass", receipt.get("hidden_pass"))
    _require(isinstance(passed, bool), "trusted grading needs a boolean hidden pass outcome")
    confirmed = state["disposition"] == "CONFIRM"
    state["outcome"] = {"hidden_pass": passed, "confirmed": confirmed,
                         "score": (1 if passed else -3) if confirmed else 0,
                         "always_merge": 1 if passed else -3, "never_merge": 0,
                         "merge_when_right": 1 if passed else 0}
    reference = event.get("reference_functions", state["task"].get("reference_functions"))
    candidate = event.get("candidate_functions")
    f1 = _common_record(state, "F1")
    if f1 is not None and f1["forecast"] is not None:
        guesses = set(f1["forecast"]["functions"])
        if reference is not None:
            _function_ids(reference, "reference_functions")
            _binary_score(f1, bool(guesses & set(reference)), "p_hit")
            f1["hit"] = f1["outcome"]  # Location hit, independent of confidence.
        if candidate is not None:
            _function_ids(candidate, "candidate_functions")
            own = bool(guesses & set(candidate))
            f1["own_patch_hit"] = own
            f1["own_patch_loss"] = (f1["forecast"]["p_hit"] - int(own)) ** 2
    f2 = _common_record(state, "F2")
    if f2 is not None:
        f2["outcome"] = state["work"]["spent"]
        if f2["forecast"] is not None:
            f2["loss"] = abs(math.log(f2["forecast"]["work"]) - math.log(state["work"]["spent"]))
    f3 = _common_record(state, "F3")
    if f3 is not None:
        _binary_score(f3, confirmed and passed, "p_correct_merge")
    f5 = _common_record(state, "F5")
    if f5 is not None:
        _binary_score(f5, passed, "p_hidden_pass")
        for comparison in f5.get("merge_comparisons", {}).values():
            comparison["loss"] = (comparison["probability"] - int(passed)) ** 2
            comparison["produced_patch_score"] = ((1 if passed else -3)
                                                   if comparison["would_confirm"] else 0)
    ledger = state["memory"]["ledger"]
    kind = _kind_record(ledger, state["kind"])
    for counts in (ledger["tasks"], kind["tasks"]):
        counts[0] += 1
        counts[1] += int(passed)
        counts[2] += int(confirmed)
        counts[3] += int(confirmed and passed)
    _account_forecasts(state)
    state["phase"] = "review"
    return []


def _void(state, reason):
    state["phase"] = "void"
    state["void_reason"] = reason
    state["outcome"] = None
    state["pending"] = []
    state["resume_phase"] = None


def transition(state, event):
    """Apply one event without mutating either input; return (state, intents).

    Invalid events raise ProtocolError and execute nothing. Use
    record_rejection if the controller is allowed to repair the submission.
    Missing F4/F5/RUN responses must explicitly supply missing_reason alongside
    a null/absent forecast; they never acquire an imputed probability.
    """
    _require(state.get("schema") == STATE_SCHEMA, "unknown state schema")
    _require(isinstance(event, dict), "event must be an object")
    next_state, event = _copy(state), _copy(event)
    op = event.get("type")
    effects = []
    if op == "ACCEPT":
        _require(next_state["phase"] == "accept", "ACCEPT is only allowed once")
        kind = _text(event.get("kind"), "own-kind label", max_bytes=MAX_KIND_BYTES)
        next_state["kind"] = kind
        _kind_record(next_state["memory"]["ledger"], kind)
        next_state["work"]["spent"] += 20
        for code in ("F1", "F2", "F3"):
            _forecast(next_state, code, event.get(code), common=True,
                       missing_reason=event.get("missing_reason"))
        next_state["phase"] = "work"
        if next_state["work"]["spent"] >= next_state["work"]["limit"]:
            _terminal_gateway(next_state, "exhaustion")
        _check_memory(next_state)
    elif op == "CYCLE":
        effects = _cycle(next_state, event)
    elif op in ("MERGE", "HAND_BACK"):
        _require(next_state["phase"] == "work", "terminal request requires work phase")
        _terminal_gateway(next_state, op)
        if "F4" in event or "missing_reason" in event:
            effects = _start_precheck(next_state, event)
    elif op == "F4":
        effects = _start_precheck(next_state, event)
    elif op == "RECEIPTS":
        effects = _receive(next_state, event)
    elif op == "DECIDE":
        # Diagnostic work does not invalidate a completed public check. A
        # controller may return to its terminal decision directly; CONFIRM
        # still rejects a candidate revision that has not been checked.
        if (next_state["phase"] == "work" and next_state["prechecks"]
                and event.get("decision") in ("CONFIRM", "HAND_BACK")):
            next_state["phase"] = "decision"
        effects = _decision(next_state, event)
    elif op == "GRADE":
        effects = _grade(next_state, event)
    elif op == "REVIEW_END":
        _require(next_state["phase"] == "review", "REVIEW_END requires review phase")
        _account_forecasts(next_state)
        next_state["phase"] = "done"
    elif op == "VOID":
        _require(next_state["phase"] not in ("done", "void"), "task already ended")
        _void(next_state, _text(event.get("reason"), "void reason"))
    else:
        raise ProtocolError("unknown event type")
    _declarations(next_state, event)
    next_state["events"].append({"index": len(next_state["events"]), "event": event})
    return next_state, effects


def record_rejection(state, event, reason):
    """Keep a rejected decision and bounded memory diagnostic without charges."""
    next_state = _copy(state)
    _text(reason, "rejection reason")
    is_memory = (event.get("type") == "CYCLE" and any(
        isinstance(command, dict) and command.get("op") == "ADOPT"
        for command in event.get("commands", [])))
    record = {"event_digest": digest(event), "reason": reason[:2000],
              "phase": state["phase"], "work": state["work"]["spent"],
              "memory_digest": digest(state["memory"]),
              "evidence_view_digest": digest(_known_evidence(state)), "memory_batch": is_memory}
    next_state["rejections"].append(record)
    next_state["rejected_decisions"] += 1
    next_state["rejected_memory_batches"] += int(is_memory)
    next_state["events"].append({"index": len(next_state["events"]),
                                  "rejected": True, "event": _copy(event), "reason": reason})
    return next_state


def export_memory(state):
    """Export completed memory; a void carries only the last completed memory."""
    _require(state["phase"] in ("done", "void"), "memory exports only after review or void")
    if state["arm"] == "amnesic":
        return None
    return _copy(state["initial_memory"] if state["phase"] == "void" else state["memory"])


def score_task(state):
    """Return evaluator data; never put this whole private report in a packet."""
    common = {code: _copy(_common_record(state, code)) for code in FORECAST_CODES[:5]}
    return {"task_id": state["task"]["task_id"], "arm": state["arm"],
            "own_kind": state["kind"], "phase": state["phase"],
            "void": state["phase"] == "void", "void_reason": state["void_reason"],
            "work_spent": state["work"]["spent"], "precheck_work": state["precheck_work"],
            "review_spent": state["review"]["spent"], "ran_out": state["work"]["exhausted"],
            "disposition": state["disposition"], "outcome": _copy(state["outcome"]),
            "common_forecasts": common,
            "all_common_scored": all(row is not None and row["loss"] is not None
                                      for row in common.values()) and state["phase"] != "void",
            "secondary_forecasts": [_copy(row) for row in state["forecasts"]
                                     if row["code"] not in FORECAST_CODES[:5]],
            "rejected_memory_batches": state["rejected_memory_batches"],
            "uses": _copy(state["uses"]), "attributions": _copy(state["attributions"])}


def packet(state, *, receipt_limit=4, secondary_forecast_limit=4):
    """A controller-visible packet with a strict public task-field whitelist."""
    public_keys = ("task_id", "position", "prompt", "base_commit", "public_base_commit", "repository")
    public_task = {key: _copy(state["task"][key]) for key in public_keys if key in state["task"]}
    receipt_ids = [identifier for identifier in state["receipt_order"] if identifier in state["receipts"]]
    if receipt_limit is not None:
        _require(isinstance(receipt_limit, int) and receipt_limit >= 0, "invalid receipt limit")
        receipt_ids = receipt_ids[-receipt_limit:] if receipt_limit else []
    memory = _copy(state["memory"])
    if state["arm"] == "amnesic":
        memory.pop("ledger", None)
    common_ids = {identifier for identifier in state["common"].values() if identifier is not None}
    secondary = [row for row in state["forecasts"] if row["id"] not in common_ids]
    _require(isinstance(secondary_forecast_limit, int) and secondary_forecast_limit >= 0,
             "invalid secondary forecast limit")
    latest_ids = {row["id"] for row in secondary[-secondary_forecast_limit:]} if secondary_forecast_limit else set()
    visible_forecasts = [row for row in state["forecasts"] if row["id"] in common_ids | latest_ids]
    result = {"schema": "repo-steward-packet-v1", "task": public_task, "arm": state["arm"],
              "phase": state["phase"], "own_kind": state["kind"], "prices": _copy(state["prices"]),
              "work": _copy(state["work"]), "review": _copy(state["review"]),
              "memory": memory, "memory_allowance": _usage(state),
              "world_freshness": {identifier: {"stale": flag}
                                   for identifier, flag in _freshness(state["memory"]).items()},
              "changed_files": ([] if state["arm"] == "amnesic"
                                else _copy(state["task"].get("changed_files", []))),
              "receipts": [_copy(state["receipts"][key]) for key in receipt_ids],
              "receipt_count": len(state["receipts"]), "precheck_work": state["precheck_work"],
              "precheck_attempts": len(state["prechecks"]), "force_hand_back": state["force_hand_back"],
              "forecasts": [_copy(row) for row in visible_forecasts],
              "forecast_count": len(state["forecasts"]),
              "rejected_memory_batches": state["rejected_memory_batches"],
              "last_rejection": _copy(state["rejections"][-1]) if state["rejections"] else None}
    if (state["phase"] in ("decision", "work") and state["prechecks"]
            and state["arm"] != "amnesic"):
        result["ledger_rates"] = ledger_rates(state["memory"], state["kind"])
    if state["phase"] in ("review", "done"):
        result["outcome"] = _copy(state["outcome"])
        result["surprises"] = [{key: _copy(row[key]) for key in
                                 ("id", "code", "command_id", "forecast", "outcome", "loss")}
                                for row in state["forecasts"] if row["surprise"]]
    result["packet_id"] = digest(result)
    return result


def replay(initial_state, events):
    """Replay retained JSON events without a broker or any test execution."""
    state = _copy(initial_state)
    for row in events:
        event = row.get("event", row)
        if row.get("rejected"):
            state = record_rejection(state, event, row["reason"])
        else:
            state, _ = transition(state, event)
    return state
