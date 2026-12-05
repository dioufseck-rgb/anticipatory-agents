"""A four-trial LangGraph probe of executable forecasts and live choices.

The world advances once, after selection. This is not a timed DEVS experiment.
Live decisions enter through LangGraph interrupts and JSON responses; no provider
credentials are required by this file. Only execute() can mutate the world.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import json
import operator
import os
from pathlib import Path
from typing import Annotated, TypedDict

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


SCHEMA = "langgraph-transition-probe-v1"
ACTIONS = ("WAIT", "ACTIVATE")
OBJECTIVE = {"threshold": 10, "activation_cost": 2, "overload_cost": 10}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary.replace(path)


def natural(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("expected a nonnegative integer")
    return value


def model(inflow, *, version=1, evidence=None):
    return {"inflow": natural(inflow), "capacity": 4, "version": version,
            "evidence": list(evidence or []),
            "transition": "max(0, q + inflow - capacity * (action == ACTIVATE))"}


def project(q, adopted, action, objective):
    """Pure prediction: receives no environment object, path or true parameters."""
    if action not in ACTIONS:
        raise ValueError("invalid action")
    after = max(0, q + adopted["inflow"] - adopted["capacity"] * (action == "ACTIVATE"))
    overloaded = after > objective["threshold"]
    loss = objective["activation_cost"] * (action == "ACTIVATE") + objective["overload_cost"] * overloaded
    return {"action": action, "q_before": q, "q_after": after,
            "overloaded": overloaded, "loss": loss, "model_version": adopted["version"],
            "model_sha256": digest(adopted)}


class World:
    """Separate actual state. A repeated execution ID returns the same receipt."""
    def __init__(self, path):
        self.path = Path(path)

    def observe(self):
        return {"q": read(self.path)["q"], "objective": copy.deepcopy(OBJECTIVE)}

    def execute(self, action, execution_id):
        actual = read(self.path)
        previous = actual["receipts"].get(execution_id)
        if previous:
            if previous["action"] != action:
                raise ValueError("execution identity reused with a different action")
            return previous
        if actual["receipts"]:
            raise ValueError("each trial permits exactly one actual transition")
        before = actual["q"]
        # Deliberately independent of project(): only actual parameters are used.
        after = max(0, before + actual["true_inflow"])
        if action == "ACTIVATE":
            after = max(0, after - actual["true_capacity"])
        overloaded = after > OBJECTIVE["threshold"]
        loss = (OBJECTIVE["activation_cost"] if action == "ACTIVATE" else 0)
        loss += OBJECTIVE["overload_cost"] if overloaded else 0
        receipt = {"id": execution_id, "action": action, "q_before": before,
                   "q_after": after, "overloaded": overloaded, "loss": loss,
                   "world_transition": 1}
        actual["q"] = after
        actual["receipts"][execution_id] = receipt
        write(self.path, actual)
        return receipt


class State(TypedDict, total=False):
    trial: str
    adopted_model: dict
    initial_model: dict
    observation: dict
    forecasts: list[dict]
    choice: dict
    receipt: dict
    discrepancy: dict
    revision: dict
    trace: Annotated[list[dict], operator.add]


def request(kind, fields):
    value = {"schema": SCHEMA, "kind": kind, **fields}
    value["request_sha256"] = digest(value)
    return value


def build(world, saver):
    def observe(state):
        value = world.observe()
        return {"observation": value, "trace": [{"node": "observe", "value": value}]}

    def adopt(state):
        adopted = copy.deepcopy(state["adopted_model"])
        natural(adopted["inflow"])
        natural(adopted["capacity"])
        return {"initial_model": adopted, "trace": [{"node": "model", "model": adopted}]}

    def forecast(state):
        before = digest(state)
        q, objective = state["observation"]["q"], state["observation"]["objective"]
        rows = [project(q, copy.deepcopy(state["adopted_model"]), a, objective) for a in ACTIONS]
        assert digest(state) == before, "projection mutated its input"
        return {"forecasts": rows, "trace": [{"node": "project", "forecasts": rows}]}

    def choose(state):
        packet = request("choose", {"observation": state["observation"],
                         "adopted_model": state["adopted_model"], "forecasts": state["forecasts"],
                         "instruction": "Choose WAIT or ACTIVATE to minimize projected total loss. "
                         "These are model-based forecasts, not observed future outcomes. "
                         "Give one short decision reason. Do not invent additional observations.",
                         "response_schema": {"request_sha256": "copy request digest",
                                             "action": "WAIT or ACTIVATE", "reason": "short reason"}})
        response = interrupt(packet)
        if response.get("request_sha256") != packet["request_sha256"]:
            raise ValueError("response does not match this decision packet")
        if response.get("action") not in ACTIONS or not isinstance(response.get("reason"), str):
            raise ValueError("invalid decision response")
        # Accept either legal action; optimality is evaluated afterward, not enforced.
        return {"choice": response, "trace": [{"node": "choose", "response": response}]}

    def execute(state):
        receipt = world.execute(state["choice"]["action"], state["trial"] + "/transition-1")
        return {"receipt": receipt, "trace": [{"node": "execute", "receipt": receipt}]}

    def compare(state):
        chosen = next(f for f in state["forecasts"] if f["action"] == state["choice"]["action"])
        receipt = state["receipt"]
        delta = {"q_error": receipt["q_after"] - chosen["q_after"],
                 "loss_error": receipt["loss"] - chosen["loss"],
                 "surprise": receipt["q_after"] != chosen["q_after"]}
        return {"discrepancy": delta, "trace": [{"node": "compare", "discrepancy": delta}]}

    def revise(state):
        packet = request("revise", {"observation": state["observation"],
                         "adopted_model": state["adopted_model"], "choice": state["choice"],
                         "forecasts": state["forecasts"], "receipt": state["receipt"],
                         "discrepancy": state["discrepancy"],
                         "instruction": "Propose only parameter updates identifiable from this receipt "
                         "under the stated transition family. An empty patch is allowed. Do not infer "
                         "unobserved action capacity from a WAIT transition. Give a short explanation.",
                         "response_schema": {"request_sha256": "copy request digest",
                                             "patch": {"inflow": "optional nonnegative integer",
                                                       "capacity": "optional nonnegative integer"},
                                             "evidence": [state["receipt"]["id"]],
                                             "reason": "short explanation"}})
        response = interrupt(packet)
        if response.get("request_sha256") != packet["request_sha256"]:
            raise ValueError("response does not match this revision packet")
        patch = response.get("patch")
        if not isinstance(patch, dict) or set(patch) - {"inflow", "capacity"}:
            raise ValueError("invalid parameter patch")
        for value in patch.values():
            natural(value)
        if response.get("evidence") != [state["receipt"]["id"]]:
            raise ValueError("revision must cite this observed receipt")
        if not isinstance(response.get("reason"), str):
            raise ValueError("revision needs a reason")
        adopted = copy.deepcopy(state["adopted_model"])
        adopted.update(patch)
        adopted["version"] += 1
        adopted["evidence"] = response["evidence"]
        return {"adopted_model": adopted, "revision": response,
                "trace": [{"node": "revise", "response": response, "model": adopted}]}

    graph = StateGraph(State)
    for name, node in [("observe", observe), ("model", adopt), ("project", forecast),
                       ("choose", choose), ("execute", execute), ("compare", compare), ("revise", revise)]:
        graph.add_node(name, node)
    sequence = [START, "observe", "model", "project", "choose", "execute", "compare"]
    for left, right in zip(sequence, sequence[1:]):
        graph.add_edge(left, right)
    graph.add_conditional_edges("compare", lambda s: "revise" if s["discrepancy"]["surprise"] else END,
                               {"revise": "revise", END: END})
    graph.add_edge("revise", END)
    return graph.compile(checkpointer=saver)


def prepare(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    specs = {"trial_a": (4, model(4)), "trial_b": (1, model(1)), "trial_c": (4, model(1))}
    for name, (truth, adopted) in specs.items():
        create_trial(root, name, truth, adopted)
    versions = {name: importlib.metadata.version(name) for name in
                ["langgraph", "langgraph-checkpoint", "langgraph-checkpoint-sqlite", "langchain-core"]}
    write(root / "manifest.json", {"schema": SCHEMA, "versions": versions,
          "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          "design": "Four one-transition trials; fourth is a fresh matched reset using trial_c's revision.",
          "live_controller": "fresh isolated context per trial; same context may review its own receipt",
          "world_time": "one logical transition after selection; no deliberation-time claim"})


def create_trial(root, name, truth, adopted):
    trial = Path(root) / name
    trial.mkdir(exist_ok=False)
    write(trial / "environment.json", {"q": 7, "true_inflow": truth, "true_capacity": 4, "receipts": {}})
    write(trial / "input.json", {"trial": name, "adopted_model": adopted, "trace": []})


def advance(root, name, response=None):
    root, trial = Path(root), Path(root) / name
    manifest = read(root / "manifest.json")
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != manifest["source_sha256"]:
        raise ValueError("runner changed after collection was initialized")
    with SqliteSaver.from_conn_string(str(root / "checkpoints.sqlite")) as saver:
        graph = build(World(trial / "environment.json"), saver)
        config = {"configurable": {"thread_id": name}}
        snapshot = graph.get_state(config)
        if response:
            packet = read(trial / "packet.json")
            reply = read(response)
            if reply.get("request_sha256") != packet["request_sha256"]:
                raise ValueError("response/packet mismatch")
            write(trial / (packet["kind"] + "_response.json"), reply)
            result = graph.invoke(Command(resume=reply), config)
        elif snapshot.values:
            raise ValueError("trial already initialized; supply the pending response")
        else:
            result = graph.invoke(read(trial / "input.json"), config)
        state = graph.get_state(config).values
        write(trial / "state.json", state)
        pending = result.get("__interrupt__", [])
        if pending:
            packet = pending[0].value
            write(trial / "packet.json", packet)
            write(trial / (packet["kind"] + "_packet.json"), packet)
            phase = packet["kind"]
        else:
            phase = "done"
        world = read(trial / "environment.json")
        status = {"trial": name, "phase": phase, "committed_nodes": [x["node"] for x in state["trace"]],
                  "world_executions": len(world["receipts"]), "packet": str(trial / "packet.json") if pending else None}
        write(trial / "status.json", status)
        return status


def retest(root):
    root = Path(root)
    state = read(root / "trial_c/state.json")
    if read(root / "trial_c/status.json")["phase"] != "done" or "revision" not in state:
        raise ValueError("trial_c must finish its evidence-based review")
    create_trial(root, "trial_d", read(root / "trial_c/environment.json")["true_inflow"], state["adopted_model"])
    write(root / "trial_d/reset_provenance.json", {"fresh_matched_trial": True, "initial_q": 7,
          "prior_trial_final_q": state["receipt"]["q_after"], "model_from": "trial_c/state.json",
          "model_sha256": digest(state["adopted_model"]), "continuous_trajectory": False})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "advance", "retest"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--trial")
    parser.add_argument("--response", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.root)
        result = {"prepared": str(args.root)}
    elif args.command == "retest":
        retest(args.root)
        result = {"prepared": "trial_d", "fresh_matched_reset": True}
    else:
        if not args.trial:
            parser.error("advance requires --trial")
        result = advance(args.root, args.trial, args.response)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
