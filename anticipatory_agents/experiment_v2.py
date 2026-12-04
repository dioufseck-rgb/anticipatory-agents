"""V2: matched work-cost learning experiments with prospective audit trails."""

import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from .adaptive import AdaptivePolicy
from .cost_model import PublicReceipt, WorkCostEstimator
from .experiment import decision_record
from .policies import AnticipatoryPolicy, ReactivePolicy
from .scenarios import battery
from .v2_cases import learning_battery, observation_sequences
from .world import Action, Environment, ModelSpec, Scenario


POLICY_NAMES = (
    "reactive", "reactive_conservative", "anticipatory_forecast",
    "frozen_reserve", "instant_reserve", "confirmed_reserve", "confirmed_no_reserve",
)


def public_receipt(result):
    """Explicitly project an evaluator-only result onto the public interface."""
    return PublicReceipt(
        t=result.t, action=result.action, energy_before=result.energy_before,
        energy_after=result.energy_after, completed_work=bool(result.tasks),
        brownout=result.brownout,
    )


class FixedObserver:
    """Give an unchanged V0/V1 policy the same public feedback, without learning."""

    def __init__(self, policy):
        self.policy = policy
        self.model = policy.model
        self.name = policy.name

    def decide(self, observation):
        return self.policy.decide(observation)

    def snapshot(self):
        return {"estimate": self.model.work_cost, "updates": 0, "pending_value": None,
                "pending_count": 0, "supported": True, "learning_enabled": False}

    def observe(self, receipt):
        return {"t": receipt.t, "status": "fixed_baseline", "revision": 0,
                "previous_estimate": self.model.work_cost, "estimate": self.model.work_cost,
                "observed_cost": None, "pending_value": None, "pending_count": 0}


def v2_policies(model):
    """Fresh independent controllers for one scenario; no cross-case memory."""
    return (
        FixedObserver(ReactivePolicy(model, 4, "reactive")),
        FixedObserver(ReactivePolicy(model, 8, "reactive_conservative")),
        FixedObserver(AnticipatoryPolicy(model, True, "anticipatory_forecast")),
        AdaptivePolicy(model, "frozen_reserve", learn=False),
        AdaptivePolicy(model, "instant_reserve", confirmations=1),
        AdaptivePolicy(model, "confirmed_reserve", confirmations=2),
        AdaptivePolicy(model, "confirmed_no_reserve", confirmations=2, reserve_upper=None),
    )


def cost_segments(scenario, trace):
    """Evaluator-only exposure/adaptation records for each constant-cost segment.

    Delays are descriptive: matched observations, not segment labels, drive learning.
    A match inherited from an earlier segment is not credited as a new adoption.
    """
    starts = [0] + [t for t in range(1, scenario.horizon)
                    if scenario.actual_work_cost[t] != scenario.actual_work_cost[t - 1]]
    segments = []
    for start, end in zip(starts, starts[1:] + [scenario.horizon]):
        cost = scenario.actual_work_cost[start]
        rows = [r for r in trace if start <= r["observation"]["t"] < end]
        work = [r for r in rows if r["receipt"]["action"] == "work"]
        valid = [r for r in work if r["receipt"]["completed_work"] and not r["receipt"]["brownout"]]
        adoptions = [r for r in rows if r["learning_event"]["status"] == "updated"
                     and r["model_after"]["estimate"] == cost]
        adoption_t = adoptions[0]["observation"]["t"] if adoptions else None
        segments.append({
            "start": start, "end_exclusive": end, "actual_work_cost": cost,
            "reached": bool(rows), "work_attempts": len(work), "valid_work_observations": len(valid),
            "first_observation_t": valid[0]["observation"]["t"] if valid else None,
            "estimate_matches_at_first_reached_state": rows[0]["model_before"]["estimate"] == cost if rows else None,
            "adoption_t": adoption_t,
            "world_steps_from_segment_start_to_adoption": adoption_t - start if adoption_t is not None else None,
            "work_observations_through_adoption": sum(r["observation"]["t"] <= adoption_t for r in valid)
            if adoption_t is not None else None,
        })
    return segments


def run_episode(scenario, policy, suite="learning", forced_prefix=()):
    environment = Environment(scenario)
    trace = []
    while not environment.done:
        observation = environment.observe()
        before = policy.snapshot()
        forced = observation.t < len(forced_prefix)
        decision = (policy.record_action(observation, forced_prefix[observation.t])
                    if forced else policy.decide(observation))
        # Freeze predictions and the accepted estimate before exposing the result.
        decision_before_action = decision_record(decision)
        result = environment.step(decision.action)
        receipt = public_receipt(result)
        event = policy.observe(receipt)  # No StepResult, Scenario, or hidden cost crosses this boundary.
        trace.append({
            "observation": asdict(observation), "decision": decision_before_action,
            "model_before": before, "forced_action": forced, "receipt": asdict(receipt),
            "learning_event": event, "model_after": policy.snapshot(), "outcome": asdict(result),
        })

    energy_errors = [abs(r["decision"]["predicted_energy_after"] - r["outcome"]["energy_after"])
                     for r in trace]
    work = [r for r in trace if r["receipt"]["action"] == "work"]
    valid_work = [r for r in work if r["receipt"]["completed_work"] and not r["receipt"]["brownout"]]
    cost_errors = [abs(r["model_before"]["estimate"] -
                       (r["receipt"]["energy_before"] - r["receipt"]["energy_after"] - scenario.model.base_cost))
                   for r in valid_work]
    changed_work = [r for r in work if r["outcome"]["work_cost"] != scenario.model.work_cost]
    changed_valid = [r for r in changed_work if r["receipt"]["completed_work"] and not r["receipt"]["brownout"]]
    outage_starts = [t for t in range(1, scenario.horizon)
                     if scenario.actual_supply[t] == 0 and scenario.actual_supply[t - 1] == 1]
    final_model = policy.snapshot()
    summary = {
        "suite": suite, "scenario": scenario.name, "family": scenario.family, "policy": policy.name,
        "survived": not environment.brownout and environment.t == scenario.horizon,
        "tasks": environment.tasks, "successful_steps": sum(not r["outcome"]["brownout"] for r in trace),
        "attempted_steps": environment.t, "final_energy": environment.energy,
        "charges": sum(r["receipt"]["action"] == "charge" for r in trace),
        "one_step_energy_mae": sum(energy_errors) / len(energy_errors),
        "work_attempts": len(work), "valid_work_observations": len(valid_work),
        "censored_work_observations": len(work) - len(valid_work),
        "work_cost_prediction_error_sum": sum(cost_errors),
        "work_cost_prediction_mae": sum(cost_errors) / len(cost_errors) if cost_errors else None,
        "changed_cost_work_attempts": len(changed_work),
        "changed_cost_valid_observations": len(changed_valid),
        "revisions": final_model["updates"], "final_work_cost_estimate": final_model["estimate"],
        "unsupported": not final_model["supported"],
        "model_states": sum(r["decision"]["model_states"] for r in trace),
        "work_actions_pruned": sum(r["decision"].get("work_actions_pruned", 0) for r in trace),
        "outage_entry_energy": [r["observation"]["energy"] for r in trace
                                if r["observation"]["t"] in outage_starts],
        "initial_supply_forecast_error_rate": sum(abs(a - f) for a, f in
            zip(scenario.actual_supply[1:], scenario.forecast_supply[1:])) / max(1, scenario.horizon - 1),
    }
    return {"summary": summary, "cost_segments": cost_segments(scenario, trace), "trace": trace}


def matched_observations():
    """Equal exposure probes; energy resets to 11 before each sample.

    These are standardized isolated measurements, not one uninterrupted physical
    trajectory. Estimator state persists across the six measurements of a fixture.
    """
    records = []
    for name, costs in observation_sequences().items():
        for estimator_name, confirmations in (("frozen", None), ("immediate", 1), ("confirmed", 2)):
            estimator = WorkCostEstimator(confirmations=confirmations or 2)
            trace = []
            for index, actual_cost in enumerate(costs):
                prediction = estimator.estimate
                receipt = PublicReceipt(index, Action.WORK, 11, 11 - 1 - actual_cost, True, False)
                event = estimator.observe(receipt) if confirmations else {
                    "t": index, "status": "frozen", "previous_estimate": prediction,
                    "estimate": prediction, "observed_cost": actual_cost,
                    "pending_value": None, "pending_count": 0, "revision": 0,
                }
                trace.append({"sample": index, "prediction_before_sample": prediction,
                              "receipt": asdict(receipt), "observed_cost": actual_cost,
                              "absolute_error": abs(prediction - actual_cost), "event": event})
            records.append({"fixture": name, "estimator": estimator_name,
                            "samples": len(costs), "revisions": estimator.snapshot()["updates"],
                            "final_estimate": estimator.estimate,
                            "prospective_mae": sum(r["absolute_error"] for r in trace) / len(trace),
                            "trace": trace})
    return {"description": "Identical successful WORK receipts; energy reset to 11 for each measurement. "
            "Predictions precede receipt updates. These fixtures isolate estimator behavior from action selection.",
            "records": records}


def model_intervention():
    supply = (1,) * 10 + (0,) * 7
    scenario = Scenario("common_history_model_intervention", "causal_fixture", 11,
                        supply, supply, (5,) * 17)
    prefix = (Action.WORK, Action.CHARGE, Action.WORK, Action.CHARGE, Action.CHARGE,
              Action.IDLE, Action.IDLE, Action.IDLE)
    episodes = [run_episode(scenario, policy, suite="causal_fixture", forced_prefix=prefix) for policy in (
        AdaptivePolicy(scenario.model, "frozen_reserve", learn=False),
        AdaptivePolicy(scenario.model, "confirmed_reserve", confirmations=2),
    )]
    t = len(prefix)
    comparison = [{"policy": e["summary"]["policy"],
                   "observation": e["trace"][t]["observation"],
                   "estimate": e["trace"][t]["model_before"]["estimate"],
                   "decision": e["trace"][t]["decision"],
                   "survived": e["summary"]["survived"], "tasks": e["summary"]["tasks"]}
                  for e in episodes]
    return {"description": "The first eight actions are externally forced, giving both controllers identical "
            "physical histories and two cost-5 WORK observations. At t=8 only the accepted WORK-cost model "
            "differs; the forecast, reserve gate, search, and objective agree. Subsequent actions are free.",
            "scenario": asdict(scenario), "forced_prefix": [a.value for a in prefix],
            "comparison": comparison, "episodes": episodes}


def aggregate(episodes):
    rows = []
    for suite in ("learning", "legacy"):
        suite_episodes = [e for e in episodes if e["summary"]["suite"] == suite]
        for family in ["all"] + sorted({e["summary"]["family"] for e in suite_episodes}):
            for policy in POLICY_NAMES:
                group = [e["summary"] for e in suite_episodes if e["summary"]["policy"] == policy
                         and (family == "all" or e["summary"]["family"] == family)]
                if not group:
                    continue
                n_work = sum(r["valid_work_observations"] for r in group)
                rows.append({
                    "suite": suite, "family": family, "policy": policy, "episodes": len(group),
                    "survived": sum(r["survived"] for r in group), "tasks": sum(r["tasks"] for r in group),
                    "successful_steps": sum(r["successful_steps"] for r in group),
                    "mean_energy_mae": sum(r["one_step_energy_mae"] for r in group) / len(group),
                    "valid_work_observations": n_work,
                    "work_cost_prediction_mae": sum(r["work_cost_prediction_error_sum"] for r in group) / n_work if n_work else None,
                    "changed_cost_work_attempts": sum(r["changed_cost_work_attempts"] for r in group),
                    "changed_cost_valid_observations": sum(r["changed_cost_valid_observations"] for r in group),
                    "episodes_without_changed_cost_observation": sum(r["changed_cost_valid_observations"] == 0 for r in group),
                    "revisions": sum(r["revisions"] for r in group),
                    "censored_work_observations": sum(r["censored_work_observations"] for r in group),
                    "unsupported_episodes": sum(r["unsupported"] for r in group),
                    "model_states": sum(r["model_states"] for r in group),
                })
    return rows


def paired_comparisons(episodes):
    """Report matched outcomes in the planner's actual lexicographic priority."""
    indexed = {(e["summary"]["suite"], e["summary"]["scenario"], e["summary"]["policy"]): e["summary"]
               for e in episodes}
    comparisons = []
    pairs = (("instant_reserve", "frozen_reserve"), ("confirmed_reserve", "frozen_reserve"),
             ("confirmed_reserve", "instant_reserve"), ("confirmed_reserve", "confirmed_no_reserve"))
    for suite in ("learning", "legacy"):
        names = sorted({e["summary"]["scenario"] for e in episodes if e["summary"]["suite"] == suite})
        for candidate, control in pairs:
            cases = []
            for name in names:
                a, b = indexed[suite, name, candidate], indexed[suite, name, control]
                def score(row):
                    return (int(row["survived"]), row["successful_steps"], row["tasks"], row["final_energy"])
                cases.append({"scenario": name, "family": a["family"], "candidate_score": score(a),
                              "control_score": score(b),
                              "outcome": "better" if score(a) > score(b) else "worse" if score(a) < score(b) else "tied",
                              "task_delta": a["tasks"] - b["tasks"]})
            comparisons.append({"suite": suite, "candidate": candidate, "control": control,
                                **{outcome: sum(c["outcome"] == outcome for c in cases)
                                   for outcome in ("better", "tied", "worse")}, "cases": cases})
    return comparisons


def suite_overlap():
    """Identify repeated dynamics across suites, ignoring scenario names."""
    def identity(scenario):
        return (scenario.initial_energy, scenario.actual_supply, scenario.forecast_supply,
                scenario.actual_work_cost, scenario.model)
    legacy = {identity(s): s.name for s in battery()}
    matches = [{"learning_case": s.name, "legacy_case": legacy[identity(s)]}
               for s in learning_battery() if identity(s) in legacy]
    return {"primary_cases": len(learning_battery()), "overlap_count": len(matches),
            "primary_dynamics_absent_from_legacy": len(learning_battery()) - len(matches),
            "matches": matches}


def report(rows, probes, intervention, pairs, provenance):
    lines = ["# V2 — Learning an effective action cost", "",
             "This is a deterministic diagnostic experiment: 48 predeclared learning cases and 27 previously "
             "seen regression cases, each with seven policies (525 episodes). Six matched observation sequences "
             "and one two-controller causal fixture are reported separately. No API, LLM, or external training "
             "is used. Parameters were not selected from these outcomes. Four primary cases reproduce legacy "
             "dynamics; 44 have dynamics absent from that suite. See `suite_overlap.json`.", "",
             "## Comparisons", "",
             "The fixed, immediate, and confirmed reserve planners share a WORK eligibility rule: energy must be "
             "at least 8 at every simulated WORK state. This comes from the supplied upper bound 7 plus base "
             "cost 1. The accepted point estimate governs predictions; pending evidence does not alter it. "
             "The confirmed learner requires two matching informative WORK observations. This is a deterministic "
             "evidence rule, not statistical confidence or a learned bound.", "",
             "Survival precedes uptime, completed work, and final energy. Tasks accumulated before brownout "
             "remain in the task total. WORK-cost MAE uses predictions made before each successful WORK receipt; "
             "its denominator is shown. It excludes censored failed work. Policies select their own observations, "
             "so closed-loop error averages are not matched prediction tests.", "",
             "## Primary 48-case battery", "",
             "| Policy | Survived | Work | Work-cost MAE | Exact WORK samples | Revisions | Censored WORK |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        if r["suite"] == "learning" and r["family"] == "all":
            lines.append(f"| {r['policy']} | {r['survived']}/{r['episodes']} | {r['tasks']} | "
                         f"{r['work_cost_prediction_mae']:.3f} | {r['valid_work_observations']} | "
                         f"{r['revisions']} | {r['censored_work_observations']} |")
    lines += ["", "## Matched policy outcomes", "",
              "Better/worse uses each complete realized objective tuple: survival, successful steps, work, "
              "final energy. A difference in final energy can break an otherwise equal result.", "",
              "| Suite | Candidate | Control | Better | Tied | Worse |", "| --- | --- | --- | ---: | ---: | ---: |"]
    for p in pairs:
        lines.append(f"| {p['suite']} | {p['candidate']} | {p['control']} | {p['better']} | {p['tied']} | {p['worse']} |")
    lines += ["", "## Identical-observation estimator probes", "",
              probes["description"], "",
              "| Observation sequence | Estimator | Prospective MAE | Accepted revisions | Final estimate |",
              "| --- | --- | ---: | ---: | ---: |"]
    for p in probes["records"]:
        lines.append(f"| {p['fixture']} | {p['estimator']} | {p['prospective_mae']:.3f} | {p['revisions']} | {p['final_estimate']} |")
    lines += ["", "Two confirmations reject one isolated observed deviation but delay learning a persistent change. "
              "A two-sample transient is accepted. Under alternating observations, refusing to change the point "
              "estimate does not amount to learning the alternating process.", "",
              "## Same history, state, forecast, and reserve; different learned model", "",
              intervention["description"], ""]
    for r in intervention["comparison"]:
        lines.append(f"- {r['policy']}: estimate **{r['estimate']}**, next action **{r['decision']['action']}**, "
                     f"survived **{r['survived']}**, total completed work **{r['tasks']}**.")
    lines += ["", "The forced prefix is an experimental intervention, not a spontaneously chosen policy history. "
              "The first action contrast uses the declared tie order: WORK is among the best modeled choices "
              "at estimate 3, while CHARGE and IDLE tie at estimate 5. The updated model rules out WORK as a "
              "survivable option here; CHARGE is not the only survivable immediate action. "
              "The learner changes its own effective cost model; it does not repair the cause of the cost increase.", "",
              "## Complete family results and observed exposure", "",
              "Changed-cost samples are informative WORK receipts whose actual cost differs from nominal 3. "
              "A timed pulse may pass while the policy charges. Such a missed pulse is not evidence of filtering. "
              "The no-exact-sample count is not a zero-exposure count: a failed changed-cost WORK attempt is "
              "an exposure but yields no exact cost sample. Aggregate rows also include nominal cases.", "",
              "| Suite | Family | Policy | Survived | Work | Changed-cost exact samples | No exact changed-cost sample | Revisions |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        if r["family"] != "all":
            lines.append(f"| {r['suite']} | {r['family']} | {r['policy']} | {r['survived']}/{r['episodes']} | "
                         f"{r['tasks']} | {r['changed_cost_valid_observations']} | "
                         f"{r['episodes_without_changed_cost_observation']} | {r['revisions']} |")
    lines += ["", "## Limits", "",
              "- Energy measurements and base cost are exact and known. A successful WORK result identifies one "
              "effective cost; this does not identify whether a broader system has actuator damage, an external "
              "load, or a faulty sensor.",
              "- The supported cost interval [1,7] and reserve are supplied assumptions. Brownout is censored. "
              "Out-of-support measurements disable WORK in the adaptive controller, but this does not guarantee "
              "survival or validate the environment model.",
              "- The new battery uses truthful supply forecasts. The legacy suite retains false and unannounced "
              "outages as previously seen regression coverage.",
              "- Pending confirmations can span charging or idling. They count observed WORK results, not "
              "consecutive world steps. Action-dependent sampling can make alternating costs look stable.",
              "- With capacity 12 and the energy-8 gate, cost-5 WORK leaves at most 6 energy. A two-world-step "
              "pulse therefore cannot produce two cost-5 WORK observations for a reserve policy. The matched "
              "double-pulse probe deliberately tests two observed samples with energy reset between them.",
              "- The reserve protects an immediate WORK expenditure under the bound, not an entire future plan. "
              "No-reserve agents may fail before enough learning evidence is available.",
              "- The model assumes the current accepted cost persists through the remaining finite horizon. "
              "It does not infer changepoints, learn a transition distribution, or anticipate the next cost shock.",
              "- These are designed mechanisms and cases, not a statistical sample or a general performance "
              "claim. There is no measurement of consciousness, full organizational closure, or recursive "
              "self-improvement. Resource units are synthetic.",
              "- The interface is a logical information boundary, not a security sandbox against arbitrary code.",
              "", "## Reproduce", "", "```bash", "python3 -m unittest discover -s tests -v",
              "python3 -m anticipatory_agents --experiment v2 --output results-replay", "```", "",
              "`episodes.json` retains all predictions, plans, receipts, updates, hidden evaluator outcomes, "
              "and per-segment exposure/adaptation delays. `paired_comparisons.json` retains every tie, gain, "
              "and regression. `matched_observations.json` and `model_intervention.json` retain diagnostic traces.", "",
              f"Source-and-protocol SHA-256: `{provenance['source_digest']}`.", ""]
    return "\n".join(lines)


def run(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    paths = sorted((root / "anticipatory_agents").glob("*.py")) + [root / "experiment_plan_v02.json"]
    hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    provenance = {"source_files": hashes,
                  "source_digest": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
                  "python_requirement": ">=3.10", "external_dependencies": [], "randomness": "none",
                  "primary_cases": 48, "legacy_cases": 27, "policies": list(POLICY_NAMES),
                  "tuning": "None; protocol and parameters fixed before battery execution."}
    suites = (("learning", learning_battery()), ("legacy", battery()))
    scenarios = [{"suite": suite, **asdict(s)} for suite, cases in suites for s in cases]
    episodes = [run_episode(s, policy, suite) for suite, cases in suites for s in cases
                for policy in v2_policies(s.model)]
    probes, intervention = matched_observations(), model_intervention()
    rows, pairs = aggregate(episodes), paired_comparisons(episodes)
    data = {"scenarios.json": scenarios, "episodes.json": episodes, "aggregate.json": rows,
            "matched_observations.json": probes, "model_intervention.json": intervention,
            "paired_comparisons.json": pairs, "suite_overlap.json": suite_overlap(), "provenance.json": provenance}
    for name, value in data.items():
        (output / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        summaries = [e["summary"] for e in episodes]
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    (output / "report.md").write_text(report(rows, probes, intervention, pairs, provenance), encoding="utf-8")
    return {"learning_cases": 48, "legacy_cases": 27, "episodes": len(episodes),
            "source_digest": provenance["source_digest"],
            "totals": [r for r in rows if r["family"] == "all"],
            "causal_fixture": [{"policy": r["policy"], "estimate": r["estimate"],
                                "action": r["decision"]["action"], "survived": r["survived"]}
                               for r in intervention["comparison"]]}
