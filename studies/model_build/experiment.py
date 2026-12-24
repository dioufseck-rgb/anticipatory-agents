"""B1 lifecycle: construct -> public checks -> freeze -> evaluate -> summarize."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import random
import time
from . import admission, domain
from .execution import Predictor
from .provider import append

HERE = Path(__file__).parent
ARMS = ("worksheet", "built", "reference", "rule")


class FrozenArtifactChanged(RuntimeError):
    pass


def inference_accounting(meters):
    meters = [m for m in meters if m is not None]
    known = [m for m in meters if m.get("tokens") is not None]
    costs = [m.get("estimated_usd") for m in meters]
    return {"attempts": len(meters), "returned_with_usage": len(known),
            "tokens": {k: sum(m["tokens"][k] for m in known) for k in ("input", "output", "cached_input")},
            "estimated_usd": sum(costs) if all(c is not None for c in costs) else None,
            "unknown_usage_requests": len(meters)-len(known)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def actor_contract():
    text = (HERE / "public_contract.md").read_text()
    return text.split("## Builder output")[0] + "\n## Decision output" + text.split("## Decision output")[1]


def build(provider, out, config, image):
    """Each replicate starts a fresh builder context. No private evaluator input."""
    out.mkdir()
    started = time.perf_counter()
    public = admission.public_checks()
    messages = [{"role": "system", "content": (HERE / "public_contract.md").read_text()},
                {"role": "user", "content": json.dumps({"task": "Build the predictor. Return source JSON only.",
                                                        "public_checks": public})}]
    attempts = []
    accepted = None
    for index in range(config["max_build_attempts"]):
        value, meter = provider.ask(f"{out.parent.name}/build/{index}", messages, "build")
        source = value.get("source") if isinstance(value, dict) and set(value) == {"source"} else None
        assessment = {"pass": False, "error_type": "invalid_source_response"}
        if isinstance(source, str) and 0 < len(source) <= 100_000:
            path = out / f"attempt-{index}.py"
            path.write_text(source)
            path.chmod(0o644)
            assessment = admission.assess(Predictor(path, image=image, timeout=config["query_timeout_seconds"]), public)
        attempts.append({"index": index, "assessment": assessment, "meter": meter})
        write(out / f"attempt-{index}.json", attempts[-1])
        if assessment["pass"]:
            accepted = path
            break
        # Provider errors are retained, never automatically retried.
        if meter["event"] == "provider_failure":
            break
        messages += [{"role": "assistant", "content": json.dumps(value)},
                     {"role": "user", "content": json.dumps({"public_check_feedback": assessment,
                                                               "task": "Revise and return source JSON."})}]
    summary = {"accepted": accepted is not None, "attempts": len(attempts),
               "construction_seconds": time.perf_counter()-started,
               "source_file": accepted.name if accepted else None,
               "source_sha256": sha(accepted) if accepted else None,
               "inference": inference_accounting([a["meter"] for a in attempts]),
               "scope": "public behavioral admission, not proof of semantic adequacy"}
    write(out / "frozen_model.json", summary)
    # A file hash is checked before/after every evaluation batch as well.
    return accepted, summary


def episode(provider, jobs, arm, predictor, tag, config, frozen_sha=None, event_sink=None):
    state = domain.initial(jobs)
    worksheet = ""
    rows = []
    while domain.remaining(state):
        if len(rows) >= 2 * len(jobs):
            raise RuntimeError("finite decision bound violated")
        began = time.perf_counter()
        legal = domain.legal_actions(state)
        q_pred = None
        query_meter = {"wall_seconds": 0.0, "simulation_calls": 0}
        query_error = None
        # This timer includes enumeration, sandbox startup, simulation and scoring.
        if arm in ("built", "reference") and predictor is not None:
            q_start = time.perf_counter()
            try:
                if frozen_sha and sha(predictor.source) != frozen_sha:
                    raise FrozenArtifactChanged("frozen model changed")
                orders, requests, n = domain.query_requests(state)
                traces, query_meter = predictor.batch(requests)
                q_pred = domain.interpret(state, orders, requests, traces, n)
                if frozen_sha and sha(predictor.source) != frozen_sha:
                    raise FrozenArtifactChanged("frozen model changed")
            except Exception as exc:
                if isinstance(exc, FrozenArtifactChanged):
                    raise
                query_error = type(exc).__name__
                q_pred = None
            query_meter["wall_seconds"] = time.perf_counter()-q_start
        elif arm == "built":
            query_error = "build_not_admitted"
        packet = {"state": deepcopy(state), "legal_actions": legal, "worksheet": worksheet,
                  "predicted_remaining_costs": q_pred, "prediction_unavailable": query_error is not None}
        if arm == "rule":
            value, meter = {"action": domain.rule(state), "worksheet": ""}, None
        else:
            value, meter = provider.ask(f"{tag}/decision/{len(rows)}",
                [{"role": "system", "content": actor_contract()},
                 {"role": "user", "content": json.dumps(packet)}], "decision")
        valid = (isinstance(value, dict) and set(value) == {"action", "worksheet"}
                 and isinstance(value["action"], str) and value["action"] in legal
                 and isinstance(value["worksheet"], str) and len(value["worksheet"]) <= 4000)
        action = value["action"] if valid else domain.rule(state)
        if valid:
            worksheet = value["worksheet"]
        decision_seconds = time.perf_counter()-began
        # Oracle scoring occurs AFTER commitment, outside measured decision time.
        q_true = domain.exact_values(state)
        regret = q_true[action] - min(q_true.values())
        after = domain.step(state, action)
        rows.append({"state": state, "legal_actions": legal, "action": action,
                     "valid": valid, "fallback": not valid, "forced": len(legal) == 1,
                     "optimal": valid and regret <= 1e-8, "regret": regret,
                     "query": query_meter, "query_error": query_error,
                     "predicted_values": q_pred, "reference_values": q_true,
                     "decision_seconds": decision_seconds, "api": meter, "after": after})
        if event_sink is not None:
            event_sink({"tag": tag, "decision_index": len(rows)-1, **rows[-1]})
        state = after
    optimal = min(domain.exact_values(domain.initial(jobs)).values())
    return {"tag": tag, "arm": arm, "jobs": jobs, "decisions": rows,
            "realized_cost": state["cost"], "optimal_cost": optimal,
            "episode_regret": state["cost"]-optimal,
            "decision_seconds": sum(r["decision_seconds"] for r in rows),
            "valid_decisions": sum(r["valid"] for r in rows),
            "invalid_decisions": sum(not r["valid"] for r in rows),
            "query_failures": sum(r["query_error"] is not None for r in rows)}


def evaluate(provider, out, config, replicate, candidate, built, image=None, fixture=False):
    ref = HERE / "reference.py"
    predictors = {"reference": Predictor(ref, image=image, trusted_fixture=fixture,
                                        timeout=config["query_timeout_seconds"]),
                  "built": Predictor(candidate, image=image, trusted_fixture=fixture,
                                    timeout=config["query_timeout_seconds"]) if candidate else None}
    # Hidden diagnostic AFTER freeze. Never feeds back to construction or changes admission.
    if candidate:
        diagnostic = admission.assess(predictors["built"], admission.hidden_checks(config["hidden_seed"] + replicate*100))
        write(out / "hidden_diagnostic.json", diagnostic)
        built["hidden_diagnostic"] = {"pass": diagnostic["pass"], "planned_traces": 96,
                                      "correct_traces": sum(c["pass"] for c in diagnostic.get("checks", []))}
    rows = []
    arm_orders = []
    rng = random.Random(config["order_seed"]+replicate)
    for i in range(config["cases_per_build"]):
        jobs = domain.generated_case(config["evaluation_seed"]+replicate*10000+i)
        arms = list(ARMS)
        rng.shuffle(arms)
        arm_orders.append(arms)
        for arm in arms:
            predictor = predictors.get(arm)
            frozen = built["source_sha256"] if arm == "built" else sha(ref) if arm == "reference" else None
            row = episode(provider, jobs, arm, predictor, f"rep-{replicate}/case-{i}/{arm}", config, frozen,
                          event_sink=lambda row: append(out / "decisions.jsonl", row))
            row.update(replicate=replicate, case=i)
            append(out / "episodes.jsonl", row)
            rows.append(row)
    write(out / "arm_orders.json", arm_orders)
    return rows


def summarize(rows, builds):
    summary = {"builds": builds, "arms": {}, "break_even": [], "statistical_status": "descriptive pilot only"}
    for arm in ARMS:
        subset = [r for r in rows if r["arm"] == arm]
        decisions = [d for r in subset for d in r["decisions"]]
        summary["arms"][arm] = {"episodes": len(subset),
            "mean_realized_cost": sum(r["realized_cost"] for r in subset)/len(subset),
            "mean_regret": sum(r["episode_regret"] for r in subset)/len(subset),
            "invalid_decisions": sum(r["invalid_decisions"] for r in subset),
            "query_failures": sum(r["query_failures"] for r in subset),
            "decisions": len(decisions), "forced_decisions": sum(d["forced"] for d in decisions),
            "optimal_valid_decisions": sum(d["optimal"] for d in decisions),
            "decision_inference": inference_accounting([d["api"] for d in decisions]),
            "construction_inference": [b.get("inference") for b in builds] if arm == "built" else [],
            "decision_seconds": sum(r["decision_seconds"] for r in subset),
            "construction_seconds": sum(b["construction_seconds"] for b in builds) if arm == "built" else 0}
    for rep, build_record in enumerate(builds):
        pair = {a: sorted([r for r in rows if r["replicate"] == rep and r["arm"] == a], key=lambda r:r["case"])
                for a in ("worksheet", "built")}
        direct_time = 0.0
        built_time = build_record["construction_seconds"]
        direct_cost = built_cost = 0.0
        direct_decisions = built_decisions = 0
        curve = []
        for index, (d, b) in enumerate(zip(pair["worksheet"], pair["built"]), 1):
            direct_time += d["decision_seconds"]
            built_time += b["decision_seconds"]
            direct_cost += d["realized_cost"]
            built_cost += b["realized_cost"]
            direct_decisions += len(d["decisions"])
            built_decisions += len(b["decisions"])
            curve.append({"episodes": index, "worksheet_seconds": direct_time, "built_seconds": built_time,
                          "worksheet_decisions": direct_decisions, "built_decisions": built_decisions,
                          "worksheet_cost": direct_cost, "built_cost": built_cost,
                          "paid_back_without_cost_increase": build_record["accepted"] and built_time <= direct_time
                                                                   and built_cost <= direct_cost + 1e-8})
        summary["break_even"].append({"replicate": rep, "curve": curve,
            "first_crossing": next((r["episodes"] for r in curve if r["paid_back_without_cost_increase"]), None),
            "sustained_crossing": next((r["episodes"] for i,r in enumerate(curve)
                                       if all(x["paid_back_without_cost_increase"] for x in curve[i:])), None)})
    return summary
