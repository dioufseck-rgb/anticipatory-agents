"""Two small live LangGraph mechanisms: timed intervention and diagnostic value.

Supplied models execute in pure projectors. Separate actual environments produce
receipts. Live controllers choose via interrupts; inferior legal choices and
unsupported model adoptions are accepted and evaluated after execution.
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

from studies import transition_diagnosis as diagnosis
from studies import transition_thermal as thermal

SCHEMA = "langgraph-more-transitions-v1"
SOURCE_FILES = ("langgraph_more_transitions.py", "transition_thermal.py", "transition_diagnosis.py")
OLD_MODEL = {"id": "unchanged", "inflow": 4, "capacity": 4}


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


def source_hashes():
    return {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in SOURCE_FILES}


def request(kind, **fields):
    value = {"schema": SCHEMA, "kind": kind, **fields}
    return {**value, "request_sha256": digest(value)}


def validate(response, packet, key, allowed):
    if response.get("request_sha256") != packet["request_sha256"]:
        raise ValueError("response does not match the pending request")
    if response.get(key) not in allowed or not isinstance(response.get("reason"), str):
        raise ValueError("invalid controller response")


class Environment:
    """Actual state. Projectors never receive this object or its private data."""

    def __init__(self, path):
        self.path = Path(path)

    def observe(self):
        actual = read(self.path)
        if actual["domain"] == "thermal":
            return {"time": actual["time"], "temperature": actual["temperature"]}
        return {"q": actual["q"], "calibration_receipt": actual["calibration_receipt"]}

    def probe(self, option, execution_id):
        actual = read(self.path)
        if execution_id in actual["probes"]:
            old = actual["probes"][execution_id]
            if old["probe"] != option:
                raise ValueError("probe ID reused with different option")
            return old
        if option not in diagnosis.PROBES or actual["probes"] or actual["receipts"]:
            raise ValueError("only one probe before control is allowed")
        value = actual["calibration_arrivals"] if option == "CHECK_ARRIVALS" else actual["q"]
        receipt = {"id": execution_id, "probe": option, "observed_value": value,
                   "q_before": actual["q"], "q_after": actual["q"], "probe_cost": 1,
                   "simulation_time_advanced": 0,
                   "scope": "completed calibration interval" if option == "CHECK_ARRIVALS"
                   else "current queue, no transition"}
        actual["probes"][execution_id] = receipt
        write(self.path, actual)
        return receipt

    def execute(self, action, execution_id):
        actual = read(self.path)
        if execution_id in actual["receipts"]:
            old = actual["receipts"][execution_id]
            if old["action"] != action:
                raise ValueError("execution ID reused with different action")
            return old
        if actual["receipts"]:
            raise ValueError("only one live control transition per case is allowed")
        if actual["domain"] == "thermal":
            receipt = {"id": execution_id, **thermal.simulate(actual["true_world"],
                                                              actual["true_self"], action)}
            actual["time"] = actual["true_world"]["horizon"]
            actual["temperature"] = receipt["final_temperature"]
        else:
            if action not in diagnosis.ACTIONS:
                raise ValueError("invalid control action")
            before = actual["q"]
            available = before + actual["true_inflow"]
            capacity = actual["true_capacity"]
            if action == "REPAIR":
                capacity = 4
                actual["true_capacity"] = 4
            elif action == "SURGE":
                capacity += 4  # Temporary boost for this interval only.
            after = max(0, available - capacity)
            action_cost = {"CONTINUE": 1, "SURGE": 6, "REPAIR": 2}[action]
            receipt = {"id": execution_id, "action": action, "q_before": before,
                       "q_after": after, "overloaded": after > 10, "action_cost": action_cost,
                       "control_loss": action_cost + (20 if after > 10 else 0),
                       "probe_cost": sum(r["probe_cost"] for r in actual["probes"].values()),
                       "world_transition": 2, "setup_cost_excluded": True}
            receipt["total_loss"] = receipt["control_loss"] + receipt["probe_cost"]
            actual["q"] = after
        actual["receipts"][execution_id] = receipt
        write(self.path, actual)
        return receipt


class State(TypedDict, total=False):
    trial: str
    domain: str
    world_model: dict
    self_model: dict
    hypotheses: list[dict]
    observation: dict
    forecasts: list[dict]
    choice: dict
    probe_receipt: dict
    conditional: dict
    candidate_models: dict
    candidate_forecasts: dict
    revision: dict
    adopted_model: dict
    model_after_action: dict
    selected_forecast: dict
    action: str
    receipt: dict
    evaluation: dict
    trace: Annotated[list[dict], operator.add]


def build(world, saver):
    def observe(state):
        observation = world.observe()
        return {"observation": observation, "trace": [{"node": "observe", "value": observation}]}

    def project(state):
        before = digest(state)
        if state["domain"] == "thermal":
            rows = [thermal.project(state["world_model"], state["self_model"], action)
                    for action in thermal.ACTIONS]
        else:
            rows = diagnosis.probe_forecasts(state["observation"]["q"], state["hypotheses"])
        assert digest(state) == before, "projection mutated its inputs"
        return {"forecasts": rows, "trace": [{"node": "project", "forecasts": rows}]}

    def choose(state):
        if state["domain"] == "thermal":
            packet = request("choose_timing", observation=state["observation"],
                world_model=state["world_model"], self_model=state["self_model"],
                forecasts=state["forecasts"],
                semantics={"unsafe": "temperature strictly above 80 at any time through tick 15",
                           "cost": "action cost plus 20 once if unsafe",
                           "event_tie": "heat before cooling at equal timestamp",
                           "clock": "declared simulated decision latency, not provider wall-clock"},
                instruction="Choose a legal action to minimize forecast total loss. Consider the entire "
                            "trajectory. Forecasts are computed from the supplied models, not future receipts.",
                response_schema={"request_sha256": "copy digest", "action": list(thermal.ACTIONS),
                                 "reason": "short reason"})
            response = interrupt(packet)
            validate(response, packet, "action", thermal.ACTIONS)
            return {"choice": response, "action": response["action"],
                    "trace": [{"node": "choose", "response": response}]}
        packet = request("choose_diagnostic", observation=state["observation"],
            previous_model=OLD_MODEL, previous_forecast_q=7, hypotheses=state["hypotheses"],
            forecasts=state["forecasts"],
            assumptions={"transition": "max(0, q + inflow - effective_capacity)",
                         "setup": "engine-issued ACTIVATE; not selected by a live controller; costs excluded",
                         "hypotheses": "two supplied alternatives, equal prior; stationary until control",
                         "probes": "cost 1, retrospective or instantaneous; no queue/time advance",
                         "SURGE": "temporary capacity boost of 4 for one interval",
                         "REPAIR": "restores capacity to 4, retained afterward",
                         "objective": "action cost plus 20 if next queue exceeds 10, plus any probe cost"},
            instruction="Choose one diagnostic or commit to a control now to minimize expected total loss. "
                        "A diagnostic forecast includes the cost of its contingent later control. "
                        "You will choose that control after receiving the actual diagnostic receipt.",
            response_schema={"request_sha256": "copy digest",
                             "option": list(diagnosis.ACTIONS + diagnosis.PROBES), "reason": "short reason"})
        response = interrupt(packet)
        validate(response, packet, "option", diagnosis.ACTIONS + diagnosis.PROBES)
        result = {"choice": response, "trace": [{"node": "choose", "response": response}]}
        if response["option"] in diagnosis.ACTIONS:
            result["action"] = response["option"]
        return result

    def probe(state):
        receipt = world.probe(state["choice"]["option"], "calibration/observation-1")
        return {"probe_receipt": receipt, "trace": [{"node": "probe", "receipt": receipt}]}

    def conditional(state):
        q = state["observation"]["q"]
        result = diagnosis.conditional_forecasts(q, state["hypotheses"], state["probe_receipt"])
        candidates = {m["id"]: {"inflow": m["inflow"], "capacity": m["capacity"]}
                      for m in [OLD_MODEL, *state["hypotheses"]]}
        forecasts = {name: [diagnosis.project(q, model, action) for action in diagnosis.ACTIONS]
                     for name, model in candidates.items()}
        return {"conditional": result, "candidate_models": candidates, "candidate_forecasts": forecasts,
                "trace": [{"node": "conditional", "value": result, "candidate_forecasts": forecasts}]}

    def revise_choose(state):
        packet = request("revise_and_control", observation=state["observation"],
            previous_model=OLD_MODEL, hypotheses=state["hypotheses"], probe_receipt=state["probe_receipt"],
            conditional=state["conditional"], candidate_models=state["candidate_models"],
            candidate_forecasts=state["candidate_forecasts"],
            instruction="Adopt a candidate pre-control model supported by the actual receipt, or retain "
                        "the posterior mixture if one cause is not identified. Choose the next control "
                        "to minimize projected loss. The already paid probe cost is 1. "
                        "SURGE is temporary; REPAIR restores capacity to 4. Cite the probe receipt.",
            response_schema={"request_sha256": "copy digest",
                             "adopt": [*state["candidate_models"], "retain_mixture"],
                             "action": list(diagnosis.ACTIONS),
                             "evidence": [state["probe_receipt"]["id"]], "reason": "short reason"})
        response = interrupt(packet)
        validate(response, packet, "action", diagnosis.ACTIONS)
        if response.get("adopt") not in [*state["candidate_models"], "retain_mixture"]:
            raise ValueError("invalid model selection")
        if response.get("evidence") != [state["probe_receipt"]["id"]]:
            raise ValueError("model adoption must cite the actual probe receipt")
        if response["adopt"] == "retain_mixture":
            model = {"hypotheses": copy.deepcopy(state["conditional"]["posterior"])}
            forecast = next(f for f in state["conditional"]["action_forecasts"]
                            if f["action"] == response["action"])
        else:
            model = copy.deepcopy(state["candidate_models"][response["adopt"]])
            forecast = next(f for f in state["candidate_forecasts"][response["adopt"]]
                            if f["action"] == response["action"])
        return {"revision": response, "adopted_model": model, "selected_forecast": forecast,
                "action": response["action"],
                "trace": [{"node": "revise_choose", "response": response, "pre_control_model": model}]}

    def execute(state):
        receipt = world.execute(state["action"], "control/transition-1")
        result = {"receipt": receipt, "trace": [{"node": "execute", "receipt": receipt}]}
        if "adopted_model" in state:
            model_after = copy.deepcopy(state["adopted_model"])
            if state["action"] == "REPAIR":
                for model in model_after.get("hypotheses", [model_after]):
                    model["capacity"] = 4
            result["model_after_action"] = model_after
        return result

    def compare(state):
        receipt = state["receipt"]
        if state["domain"] == "thermal":
            chosen = next(f for f in state["forecasts"] if f["action"] == state["action"])
            fields = ["final_temperature", "peak_temperature", "unsafe", "total_loss", "events"]
            evaluation = {"selected_forecast_exact": all(receipt[k] == chosen[k] for k in fields),
                          "choice_minimizes_supplied_loss": chosen["total_loss"] ==
                              min(f["total_loss"] for f in state["forecasts"])}
        else:
            selected = next(f for f in state["forecasts"] if f["option"] == state["choice"]["option"])
            evaluation = {"first_choice_minimizes_expected_loss": selected["expected_loss"] ==
                              min(f["expected_loss"] for f in state["forecasts"]),
                          "first_choice_expected_loss": selected["expected_loss"],
                          "actual_loss_including_probe": receipt["total_loss"]}
            if "revision" in state:
                supported = [h["id"] for h in state["conditional"]["posterior"]]
                evaluation["adopted_model_supported"] = state["revision"]["adopt"] in supported + ["retain_mixture"]
                row = next(f for f in state["conditional"]["action_forecasts"] if f["action"] == state["action"])
                evaluation["control_minimizes_posterior_loss"] = row["expected_loss"] == state["conditional"]["best_control_loss"]
                forecast = state["selected_forecast"]
                if "q_after" in forecast:
                    evaluation["selected_forecast_exact"] = (forecast["q_after"] == receipt["q_after"]
                                                            and forecast["total_loss"] == receipt["control_loss"])
        return {"evaluation": evaluation, "trace": [{"node": "compare", "evaluation": evaluation}]}

    graph = StateGraph(State)
    for name, function in [("observe", observe), ("project", project), ("choose", choose),
                           ("probe", probe), ("condition_model", conditional), ("revise_choose", revise_choose),
                           ("execute", execute), ("compare", compare)]:
        graph.add_node(name, function)
    graph.add_edge(START, "observe")
    graph.add_edge("observe", "project")
    graph.add_edge("project", "choose")
    graph.add_conditional_edges("choose", lambda s: "execute" if "action" in s else "probe",
                                {"execute": "execute", "probe": "probe"})
    graph.add_edge("probe", "condition_model")
    graph.add_edge("condition_model", "revise_choose")
    graph.add_edge("revise_choose", "execute")
    graph.add_edge("execute", "compare")
    graph.add_edge("compare", END)
    return graph.compile(checkpointer=saver)


def prepare(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    for name, delay in [("case_a", 3), ("case_b", 12)]:
        trial = root / name
        world_model = copy.deepcopy(thermal.DEFAULT_WORLD)
        self_model = {**thermal.DEFAULT_SELF, "normal_delay": delay}
        write(trial / "environment.json", {"domain": "thermal", "true_world": world_model,
              "true_self": self_model, "time": 0, "temperature": 70, "receipts": {}, "probes": {}})
        write(trial / "input.json", {"trial": name, "domain": "thermal", "world_model": world_model,
                                    "self_model": self_model, "trace": []})
    for name, inflow, capacity in [("case_c", 6, 4), ("case_d", 4, 2)]:
        q_before = 7
        q_after = max(0, q_before + inflow - capacity)
        calibration = {"id": "calibration/transition-1", "action": "ACTIVATE", "q_before": q_before,
                       "q_after": q_after, "performed_by": "engine setup", "world_transition": 1,
                       "costs_outside_evaluation": True}
        trial = root / name
        write(trial / "environment.json", {"domain": "diagnosis", "true_inflow": inflow,
              "true_capacity": capacity, "q": q_after, "calibration_arrivals": inflow,
              "calibration_receipt": calibration, "probes": {}, "receipts": {}})
        write(trial / "input.json", {"trial": name, "domain": "diagnosis",
                                    "hypotheses": copy.deepcopy(diagnosis.HYPOTHESES), "trace": []})
    versions = {name: importlib.metadata.version(name) for name in
                ["langgraph", "langgraph-checkpoint", "langgraph-checkpoint-sqlite", "langchain-core"]}
    write(root / "manifest.json", {"schema": SCHEMA, "source_sha256": source_hashes(), "versions": versions,
          "design": "Two timing cases, two diagnostic cases; four fresh live controllers, at most six responses.",
          "selection": "Accept all schema-valid legal choices; preserve inferior or unsupported choices.",
          "scope": "Supplied model laws and hypothesis menu, deterministic simulated environments.",
          "clock": "Thermal calendar uses fixed modeled deliberation latency; no real-time LLM coupling.",
          "setup": "Diagnostic calibration is engine-issued; not live-selected; costs excluded.",
          "cases": {"case_a": {"normal_delay": 3}, "case_b": {"normal_delay": 12},
                    "case_c": {"inflow": 6, "capacity": 4}, "case_d": {"inflow": 4, "capacity": 2}}})


def advance(root, name, response=None):
    root, trial = Path(root), Path(root) / name
    if source_hashes() != read(root / "manifest.json")["source_sha256"]:
        raise ValueError("runner or model changed after the experiment was initialized")
    with SqliteSaver.from_conn_string(str(root / "checkpoints.sqlite")) as saver:
        graph = build(Environment(trial / "environment.json"), saver)
        config = {"configurable": {"thread_id": name}}
        snapshot = graph.get_state(config)
        if response:
            packet, reply = read(trial / "packet.json"), read(response)
            if reply.get("request_sha256") != packet["request_sha256"]:
                raise ValueError("packet/response mismatch")
            result = graph.invoke(Command(resume=reply), config)
            write(trial / (packet["kind"] + "_response.json"), reply)
        elif snapshot.values:
            raise ValueError("case initialized; provide its pending response")
        else:
            result = graph.invoke(read(trial / "input.json"), config)
        state = graph.get_state(config).values
        write(trial / "state.json", state)
        pending = result.get("__interrupt__", [])
        if pending:
            packet = pending[0].value
            write(trial / "packet.json", packet)
            write(trial / (packet["kind"] + "_packet.json"), packet)
        actual = read(trial / "environment.json")
        status = {"trial": name, "phase": packet["kind"] if pending else "done",
                  "committed_nodes": [r["node"] for r in state["trace"]],
                  "live_control_executions": len(actual["receipts"]), "probes": len(actual["probes"]),
                  "setup_transitions": int(actual["domain"] == "diagnosis")}
        write(trial / "status.json", status)
        return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "advance"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--trial")
    parser.add_argument("--response", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.root)
        result = {"prepared": str(args.root)}
    else:
        if not args.trial:
            parser.error("advance requires --trial")
        result = advance(args.root, args.trial, args.response)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
