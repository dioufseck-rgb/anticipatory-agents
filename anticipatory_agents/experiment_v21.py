"""V2.1: separate an accepted cost estimate from a precautionary assumption."""

import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from .adaptive import AdaptivePolicy
from .cost_model import PublicReceipt
from .experiment import decision_record
from .experiment_v2 import run_episode as run_v2_episode, suite_overlap
from .provisional import ProvisionalPolicy
from .scenarios import battery
from .v2_cases import learning_battery, observation_sequences
from .v21_cases import paired_battery
from .world import Action, ModelSpec, Observation


POLICY_NAMES = ("frozen_reserve", "instant_reserve", "confirmed_reserve", "provisional_reserve")
SUITES = ("v2_reuse", "v1_regression", "paired_intervention")


def comparison_policies(model):
    return (
        AdaptivePolicy(model, "frozen_reserve", learn=False),
        AdaptivePolicy(model, "instant_reserve", confirmations=1),
        AdaptivePolicy(model, "confirmed_reserve", confirmations=2),
        ProvisionalPolicy(model, "provisional_reserve", confirmations=2),
    )


def plan_cost(row):
    return row["decision"].get("planning_work_cost", row["model_before"]["estimate"])


def run_episode(scenario, policy, suite, forced_prefix=(), pair_id=None, condition=None):
    """Reuse V2's receipt boundary, then derive explicitly evaluator-only metrics."""
    episode = run_v2_episode(scenario, policy, suite, forced_prefix)
    pending_since = None
    for row in episode["trace"]:
        before, after = row["model_before"], row["model_after"]
        t = row["observation"]["t"]
        planning_cost = plan_cost(row)
        precaution = row["decision"].get("precaution_active", False)
        row["evaluation"] = {
            "accepted_work_cost": before["estimate"], "planning_work_cost": planning_cost,
            "precaution_active": precaution,
            "policy_selected": not row["forced_action"],
            "pending_age_steps_before_action": t - pending_since if pending_since is not None else None,
            "planning_predicted_energy_after": row["decision"].get(
                "planning_predicted_energy_after", row["decision"]["predicted_energy_after"]),
            # This flag uses world truth for analysis and is never passed to a policy.
            "actual_cost_at_or_below_accepted": row["outcome"]["work_cost"] <= before["estimate"],
        }
        if after["pending_value"] is None:
            pending_since = None
        elif after["pending_value"] != before["pending_value"]:
            pending_since = t

    trace = episode["trace"]
    selected = [r for r in trace if not r["forced_action"]]
    exact = [r for r in trace if r["receipt"]["completed_work"] and not r["receipt"]["brownout"]]
    cautious = [r for r in selected if r["evaluation"]["precaution_active"]]
    pending_rows = [r for r in selected if r["model_before"]["pending_value"] is not None]
    final = trace[-1]["model_after"]
    planning_errors = [abs(plan_cost(r) - (r["receipt"]["energy_before"] -
        r["receipt"]["energy_after"] - scenario.model.base_cost)) for r in exact]
    energy_discrepancies = [abs(r["evaluation"]["planning_predicted_energy_after"] -
                               r["outcome"]["energy_after"]) for r in trace]
    ages = [r["evaluation"]["pending_age_steps_before_action"] for r in trace
            if r["evaluation"]["pending_age_steps_before_action"] is not None]
    episode["summary"].update({
        "pair_id": pair_id, "condition": condition,
        "forced_steps": len(trace) - len(selected), "selected_steps": len(selected),
        "policy_selected_tasks": sum(r["outcome"]["tasks"] for r in selected),
        "precaution_decisions": len(cautious),
        "work_decisions_under_precaution": sum(r["receipt"]["action"] == "work" for r in cautious),
        "nonwork_decisions_under_precaution": sum(r["receipt"]["action"] != "work" for r in cautious),
        "precaution_decisions_with_actual_cost_at_or_below_accepted": sum(
            r["evaluation"]["actual_cost_at_or_below_accepted"] for r in cautious),
        "decisions_with_pending_evidence": len(pending_rows),
        "maximum_pending_age_steps": max(ages, default=0),
        "pending_at_end": final["pending_value"] is not None,
        "final_pending_value": final["pending_value"], "final_pending_count": final["pending_count"],
        "precaution_at_end": final.get("precaution_active", False),
        "final_accepted_matches_last_actual_cost": final["estimate"] == scenario.actual_work_cost[-1],
        "planning_work_cost_discrepancy_sum": sum(planning_errors),
        "planning_work_cost_discrepancy_mae": sum(planning_errors) / len(planning_errors) if planning_errors else None,
        "planning_energy_discrepancy_mae": sum(energy_discrepancies) / len(energy_discrepancies),
    })
    return episode


def matched_evidence():
    """Accepted and planning quantities before each identical reset measurement."""
    records = []
    for fixture, costs in observation_sequences().items():
        for policy in comparison_policies(ModelSpec()):
            trace = []
            for t, actual_cost in enumerate(costs):
                observation = Observation(t, len(costs), 11, 1, (1,) * (len(costs) - t))
                before = policy.snapshot()
                decision = decision_record(policy.record_action(observation, Action.WORK))
                receipt = PublicReceipt(t, Action.WORK, 11, 10 - actual_cost, True, False)
                event = policy.observe(receipt)
                planning = decision.get("planning_work_cost", before["estimate"])
                trace.append({"sample": t, "accepted_before": before["estimate"],
                              "planning_before": planning, "model_before": before,
                              "receipt": asdict(receipt), "event": event, "model_after": policy.snapshot(),
                              "accepted_absolute_error": abs(before["estimate"] - actual_cost),
                              "planning_absolute_discrepancy": abs(planning - actual_cost)})
            records.append({"fixture": fixture, "policy": policy.name, "samples": len(trace),
                            "accepted_mae": sum(r["accepted_absolute_error"] for r in trace) / len(trace),
                            "planning_discrepancy_mae": sum(r["planning_absolute_discrepancy"] for r in trace) / len(trace),
                            "accepted_revisions": policy.snapshot()["updates"],
                            "final_accepted": policy.snapshot()["estimate"],
                            "trace": trace})
    return {"description": "All four rules receive identical successful WORK receipts. Energy resets to 11 "
            "before each measurement while estimator state persists. Predictions and planning assumptions "
            "are recorded before revealing the receipt. These are measurement fixtures, not continuous episodes.",
            "records": records}


def aggregate(episodes):
    rows = []
    for suite in SUITES:
        members = [e["summary"] for e in episodes if e["summary"]["suite"] == suite]
        for family in ["all"] + sorted({r["family"] for r in members}):
            for policy in POLICY_NAMES:
                group = [r for r in members if r["policy"] == policy and
                         (family == "all" or r["family"] == family)]
                if not group:
                    continue
                samples = sum(r["valid_work_observations"] for r in group)
                rows.append({
                    "suite": suite, "family": family, "policy": policy, "episodes": len(group),
                    "survived": sum(r["survived"] for r in group),
                    "tasks": sum(r["tasks"] for r in group),
                    "policy_selected_tasks": sum(r["policy_selected_tasks"] for r in group),
                    "successful_steps": sum(r["successful_steps"] for r in group),
                    "accepted_revisions": sum(r["revisions"] for r in group),
                    "accepted_work_cost_mae": sum(r["work_cost_prediction_error_sum"] for r in group) / samples if samples else None,
                    "planning_work_cost_discrepancy_mae": sum(r["planning_work_cost_discrepancy_sum"] for r in group) / samples if samples else None,
                    "exact_work_samples": samples,
                    "censored_work_attempts": sum(r["censored_work_observations"] for r in group),
                    "precaution_decisions": sum(r["precaution_decisions"] for r in group),
                    "precaution_decisions_at_or_below_accepted_actual_cost": sum(
                        r["precaution_decisions_with_actual_cost_at_or_below_accepted"] for r in group),
                    "episodes_ending_with_pending_evidence": sum(r["pending_at_end"] for r in group),
                    "episodes_ending_with_precaution": sum(r["precaution_at_end"] for r in group),
                    "episodes_with_final_accepted_matching_last_cost": sum(r["final_accepted_matches_last_actual_cost"] for r in group),
                    "maximum_pending_age_steps": max(r["maximum_pending_age_steps"] for r in group),
                    "model_states": sum(r["model_states"] for r in group),
                })
    return rows


def objective(summary):
    return (int(summary["survived"]), summary["successful_steps"], summary["tasks"], summary["final_energy"])


def comparisons(episodes):
    indexed = {(e["summary"]["suite"], e["summary"]["scenario"], e["summary"]["policy"]): e["summary"]
               for e in episodes}
    result = []
    for suite in SUITES:
        names = sorted({e["summary"]["scenario"] for e in episodes if e["summary"]["suite"] == suite})
        for control in POLICY_NAMES[:-1]:
            cases = []
            for name in names:
                candidate = indexed[suite, name, "provisional_reserve"]
                baseline = indexed[suite, name, control]
                a, b = objective(candidate), objective(baseline)
                cases.append({"scenario": name, "family": candidate["family"],
                              "candidate_score": a, "control_score": b,
                              "result": "better" if a > b else "worse" if a < b else "tied",
                              "survival_delta": int(candidate["survived"]) - int(baseline["survived"]),
                              "task_delta": candidate["tasks"] - baseline["tasks"]})
            result.append({"suite": suite, "candidate": "provisional_reserve", "control": control,
                           **{label: sum(c["result"] == label for c in cases) for label in ("better", "tied", "worse")},
                           "cases": cases})
    return result


def paired_diagnostics(episodes, specifications):
    """Audit equal information at the intervention and show both hidden continuations."""
    rows = {e["summary"]["scenario"] + "/" + e["summary"]["policy"]: e for e in episodes
            if e["summary"]["suite"] == "paired_intervention"}
    cases = []
    estimator_keys = ("estimate", "pending_value", "pending_count", "updates", "observations", "censored",
                      "violations", "supported", "confirmations", "lower", "upper", "initial_cost", "base_cost")
    for spec in specifications:
        t = spec.intervention_t
        confirmed = rows[spec.scenario.name + "/confirmed_reserve"]
        provisional = rows[spec.scenario.name + "/provisional_reserve"]
        a, b = confirmed["trace"][t], provisional["trace"][t]
        same_estimator = {k: a["model_before"][k] for k in estimator_keys} == {
            k: b["model_before"][k] for k in estimator_keys}
        same_receipts = [r["receipt"] for r in confirmed["trace"][:t]] == [
            r["receipt"] for r in provisional["trace"][:t]]
        cases.append({
            "pair_id": spec.pair_id, "condition": spec.condition, "scenario": spec.scenario.name,
            "intervention_t": t, "energy": spec.decision_energy,
            "powered_steps_after_prefix": spec.powered_steps, "outage_steps": spec.outage_steps,
            "same_prefix_receipts": same_receipts, "same_intervention_observation": a["observation"] == b["observation"],
            "same_accepted_and_pending_state": same_estimator,
            "accepted_cost": a["model_before"]["estimate"], "pending_cost": a["model_before"]["pending_value"],
            "confirmed_action": a["decision"]["action"], "provisional_action": b["decision"]["action"],
            "confirmed_planning_cost": plan_cost(a), "provisional_planning_cost": plan_cost(b),
            "confirmed_survived": confirmed["summary"]["survived"],
            "provisional_survived": provisional["summary"]["survived"],
            "confirmed_free_work": confirmed["summary"]["policy_selected_tasks"],
            "provisional_free_work": provisional["summary"]["policy_selected_tasks"],
            "provisional_final_accepted": provisional["summary"]["final_work_cost_estimate"],
            "provisional_final_pending": provisional["summary"]["final_pending_value"],
        })
    pairs = []
    for pair_id in sorted({s.pair_id for s in specifications}):
        specs = [s for s in specifications if s.pair_id == pair_id]
        first, second = specs
        t = first.intervention_t
        for policy in POLICY_NAMES:
            one, two = (rows[s.scenario.name + "/" + policy] for s in specs)
            # Hidden StepResult costs may differ on non-WORK actions; public I/O must agree.
            public_one = [(r["observation"], r["receipt"]) for r in one["trace"][:t]]
            public_two = [(r["observation"], r["receipt"]) for r in two["trace"][:t]]
            if public_one != public_two:
                raise AssertionError("Paired intervention histories differ: " + pair_id + "/" + policy)
        paired_rows = [r for r in cases if r["pair_id"] == pair_id]
        pairs.append({"pair_id": pair_id, "public_histories_match_in_both_worlds": True,
                      "conditions": paired_rows})
    instant_matches = []
    for spec in specifications:
        one = rows[spec.scenario.name + "/instant_reserve"]
        two = rows[spec.scenario.name + "/provisional_reserve"]
        instant_matches.append({"scenario": spec.scenario.name,
            "same_actions_and_outcomes": [(r["receipt"]["action"], r["outcome"]) for r in one["trace"]] ==
                                         [(r["receipt"]["action"], r["outcome"]) for r in two["trace"]]})
    return {"conditions": cases, "pairs": pairs, "immediate_behavior_check": instant_matches,
            "focal_pair_id": "e8_on2_off7"}


def case_inventory(specifications):
    def physical(s):
        return (s.initial_energy, s.actual_supply, s.forecast_supply, s.actual_work_cost, s.model)
    return {
        "previously_seen_v2_cases": 48, "previously_seen_v1_cases": 27,
        "original_suite_overlap": suite_overlap(),
        "paired_intervention_conditions": len(specifications),
        "paired_condition_pairs": len({s.pair_id for s in specifications}),
        "paired_distinct_physical_worlds": len({physical(s.scenario) for s in specifications}),
        "paired_distinct_intervention_identities": len({(physical(s.scenario), s.forced_prefix) for s in specifications}),
        "interpretation": "Different forced-prefix lengths can create distinct intervention conditions in the same "
        "physical world. Cases are designed diagnostics and correlated regression coverage, not independent samples.",
    }


def report(rows, pairs, evidence, diagnostics, provenance):
    lines = ["# V2.1 — Acting on pending evidence", "",
             "V2.1 separates the accepted WORK-cost estimate from the precautionary assumption used in planning. "
             "It retains the two-observation estimator. Planning uses the greater of the accepted cost and any "
             "pending candidate. A pending increase can affect action before it is accepted; a pending decrease "
             "does not relax the planning assumption until accepted.", "",
             "The four policies share the same energy-8 WORK gate, forecast, objective, horizon, and tie order. "
             "The gate is applied at every simulated WORK state. No pending evidence expires with time. "
             "The planning cost is a precautionary assumption among represented costs, not a confidence bound "
             "or a guarantee against future changes.", "",
             "## Results by suite", "",
             "The 48 V2 cases and 27 V1 cases have been seen before. Four dynamics overlap those suites. "
             "The controlled probes contain 24 pairs / 48 intervention conditions, representing 30 distinct "
             "physical worlds; their forced prefixes also define their identity. There are 492 episode executions: "
             "300 natural episodes and 192 forced-prefix interventions. All cases and rules were fixed before "
             "execution; outcomes did not tune them.", "",
             "| Suite | Policy | Survived | Total work | Free-choice work | Accepted revisions | Precaution decisions | Pending at end |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        if r["family"] == "all":
            lines.append(f"| {r['suite']} | {r['policy']} | {r['survived']}/{r['episodes']} | {r['tasks']} | "
                         f"{r['policy_selected_tasks']} | {r['accepted_revisions']} | {r['precaution_decisions']} | "
                         f"{r['episodes_ending_with_pending_evidence']} |")
    lines += ["", "Total work includes the common forced WORK in each intervention. Free-choice work excludes "
              "forced actions. The objective prioritizes survival, then successful steps, then completed work, "
              "then final energy. Precaution decisions count only policy-selected actions; forced actions do "
              "not establish that a precaution changed behavior.", "",
              "## Matched outcomes", "",
              "Better/tied/worse compares the full realized objective tuple, so final energy can break a tie. "
              "A task difference between policies is a matched outcome difference; the number of non-WORK "
              "decisions during precaution is not a causal estimate of work forgone.", "",
              "| Suite | Provisional compared with | Better | Tied | Worse |", "| --- | --- | ---: | ---: | ---: |"]
    for p in pairs:
        lines.append(f"| {p['suite']} | {p['control']} | {p['better']} | {p['tied']} | {p['worse']} |")
    lines += ["", "## The paired hidden continuations", "",
              "Both worlds first deliver one successful cost-5 WORK receipt. A forced common sequence brings "
              "each controller to the declared energy. Confirmed V2 and provisional V2.1 have identical accepted "
              "cost 3, pending candidate 5, count 1, observations, and physical state. The persistent world keeps "
              "cost 5; the resolved world has returned to 3. That hidden distinction cannot be read from the "
              "shared history. Policies choose freely after the prefix.", "",
              "Every proposed world admits a survival continuation: at least one powered step remains, charging "
              "can reach 11, and the subsequent outage lasts at most nine base-cost steps. This is not a promise "
              "that every policy's beliefs and choices find that continuation.", "",
              "| World condition | Policy | Survived | Free-choice work | Pending at end | Accepted model correct at end |",
              "| --- | --- | ---: | ---: | ---: | ---: |"]
    for r in rows:
        if r["suite"] == "paired_intervention" and r["family"] != "all":
            lines.append(f"| {r['family']} | {r['policy']} | {r['survived']}/{r['episodes']} | "
                         f"{r['policy_selected_tasks']} | {r['episodes_ending_with_pending_evidence']} | "
                         f"{r['episodes_with_final_accepted_matching_last_cost']} |")
    lines += ["", "### Focal pair: energy 8, two powered steps, seven outage steps", "",
              "| Hidden continuation | Confirmed first action | Provisional first action | Confirmed survival / free work | Provisional survival / free work | Final provisional accepted / pending cost |",
              "| --- | --- | --- | --- | --- | --- |"]
    for r in diagnostics["conditions"]:
        if r["pair_id"] == diagnostics["focal_pair_id"]:
            lines.append(f"| {r['condition']} | {r['confirmed_action']} | {r['provisional_action']} | "
                         f"{r['confirmed_survived']} / {r['confirmed_free_work']} | "
                         f"{r['provisional_survived']} / {r['provisional_free_work']} | "
                         f"{r['provisional_final_accepted']} / {r['provisional_final_pending']} |")
    matched = sum(r["same_actions_and_outcomes"] for r in diagnostics["immediate_behavior_check"])
    lines += ["", f"As predeclared, provisional and immediate updating have identical actions and world outcomes "
              f"in **{matched}/{len(diagnostics['immediate_behavior_check'])}** controlled conditions. Both initially "
              "plan with cost 5. The first free WORK then either confirms 5 or reveals 3. Their accepted beliefs "
              "and revision counts can differ despite identical behavior. This matrix cannot establish behavioral "
              "superiority over immediate updating.", "",
              "## Accepted predictions versus planning assumptions", "",
              "`predicted_energy_after` is always the accepted-model prediction for the chosen action. "
              "For V2.1, `plan`, `score`, and `planning_predicted_energy_after` instead describe the trajectory "
              "conditional on its precautionary planning cost. Both are frozen before the action. They are "
              "different prospective quantities, not a retrospective correction of the forecast.", "",
              evidence["description"], "",
              "| Evidence sequence | Policy | Accepted prediction MAE | Planning discrepancy | Accepted revisions |",
              "| --- | --- | ---: | ---: | ---: |"]
    for r in evidence["records"]:
        lines.append(f"| {r['fixture']} | {r['policy']} | {r['accepted_mae']:.3f} | "
                     f"{r['planning_discrepancy_mae']:.3f} | {r['accepted_revisions']} |")
    lines += ["", "The confirmed and provisional estimators receive identical evidence here and must have "
              "identical accepted estimates and revisions. The new capability is a decision connection, not "
              "a better estimator. Planning discrepancy measures how the precautionary assumption differs "
              "from a later exact sample; it is not calibration of a probabilistic prediction.", "",
              "## Complete family results", "",
              "| Suite | Family | Policy | Survived | Free work | Accepted WORK-cost MAE | Exact WORK samples | Censored WORK |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        if r["family"] != "all":
            error = "—" if r["accepted_work_cost_mae"] is None else f"{r['accepted_work_cost_mae']:.3f}"
            lines.append(f"| {r['suite']} | {r['family']} | {r['policy']} | {r['survived']}/{r['episodes']} | "
                         f"{r['policy_selected_tasks']} | {error} | {r['exact_work_samples']} | {r['censored_work_attempts']} |")
    lines += ["", "## Limits", "",
              "- Pending increases affect precaution immediately; pending decreases wait for confirmation. "
              "This asymmetry reflects the supplied survival objective and energy dynamics.",
              "- Pending evidence can persist because caution prevents another informative WORK action. "
              "Survival can improve while accepted knowledge remains wrong or unresolved.",
              "- The cost assumption is held constant through a plan. Neither policy learns a changepoint "
              "process, a probability distribution, the cause of a cost change, or a repair action.",
              "- Exact energy measurements, known base and charging costs, supported costs [1,7], and the "
              "reserve are supplied. Brownout WORK is censored. Out-of-support results disable planned WORK.",
              "- Closed-loop policies select their own evidence and may stop early. Their successful-WORK "
              "MAEs have different sample sets. Equal-evidence probes and the matched-prefix intervention "
              "address different causal questions and must remain separate.",
              "- Agent I/O remains Observation plus PublicReceipt. Hidden world cost is used only for evaluator "
              "metrics, including whether precaution persisted after the actual cost fell.",
              "- These are deterministic, related diagnostic cases. There is no population estimate, measured "
              "consciousness, full organizational closure, or recursive self-improvement claim.",
              "", "## Reproduce", "", "```bash", "python3 -m unittest discover -s tests -v",
              "python3 -m anticipatory_agents --experiment v2.1 --output results-replay", "```", "",
              "Full traces are in `episodes.json`; `paired_diagnostics.json` checks common histories and "
              "intervention states; `matched_evidence.json` separates accepted predictions and planning costs; "
              "`comparisons.json` preserves gains, ties, and regressions; `case_inventory.json` records overlap.", "",
              f"Source-and-protocol SHA-256: `{provenance['source_digest']}`.", ""]
    return "\n".join(lines)


def run(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    paths = sorted((root / "anticipatory_agents").glob("*.py")) + [
        root / "experiment_plan_v021.json", root / "experiment_plan_v02.json", root / "experiment_plan.json"]
    hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    provenance = {"source_files": hashes,
                  "source_digest": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
                  "python_requirement": ">=3.10", "external_dependencies": [], "randomness": "none",
                  "policies": list(POLICY_NAMES), "protocol": "Fixed before execution; no outcome-dependent tuning."}
    episodes, cases = [], []
    for suite, scenarios in (("v2_reuse", learning_battery()), ("v1_regression", battery())):
        for scenario in scenarios:
            cases.append({"suite": suite, "scenario": asdict(scenario), "forced_prefix": []})
            episodes.extend(run_episode(scenario, policy, suite) for policy in comparison_policies(scenario.model))
    specifications = paired_battery()
    for spec in specifications:
        cases.append({"suite": "paired_intervention", **asdict(spec)})
        episodes.extend(run_episode(spec.scenario, policy, "paired_intervention", spec.forced_prefix,
                                    spec.pair_id, spec.condition) for policy in comparison_policies(spec.scenario.model))
    rows, pairs = aggregate(episodes), comparisons(episodes)
    evidence = matched_evidence()
    diagnostics = paired_diagnostics(episodes, specifications)
    files = {"scenarios.json": cases, "episodes.json": episodes, "aggregate.json": rows,
             "comparisons.json": pairs, "matched_evidence.json": evidence,
             "paired_diagnostics.json": diagnostics, "case_inventory.json": case_inventory(specifications),
             "provenance.json": provenance}
    for name, data in files.items():
        (output / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        summaries = [e["summary"] for e in episodes]
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    (output / "report.md").write_text(report(rows, pairs, evidence, diagnostics, provenance), encoding="utf-8")
    return {"episodes": len(episodes), "case_inventory": files["case_inventory.json"],
            "source_digest": provenance["source_digest"],
            "totals": [r for r in rows if r["family"] == "all"],
            "focal_pair": [r for r in diagnostics["conditions"] if r["pair_id"] == "e8_on2_off7"]}
