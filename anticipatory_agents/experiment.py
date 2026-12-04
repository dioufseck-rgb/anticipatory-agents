"""Reproducible matched comparisons with full decision and outcome records."""

import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from .policies import AnticipatoryPolicy, policies
from .scenarios import battery
from .world import Environment, ModelSpec, Observation


def decision_record(decision):
    record = asdict(decision)
    record["action"] = decision.action.value
    return record


def run_episode(scenario, policy):
    environment = Environment(scenario)
    trace = []
    while not environment.done:
        observation = environment.observe()
        decision = policy.decide(observation)
        # This is the only invocation of the actual environment transition.
        result = environment.step(decision.action)
        trace.append({"observation": asdict(observation), "decision": decision_record(decision),
                      "outcome": asdict(result)})
    errors = [abs(item["decision"]["predicted_energy_after"] - item["outcome"]["energy_after"])
              for item in trace]
    actual_outages = [t for t in range(1, scenario.horizon)
                      if scenario.actual_supply[t] == 0 and scenario.actual_supply[t - 1] == 1]
    outage_entry_energy = [item["observation"]["energy"] for item in trace
                           if item["observation"]["t"] in actual_outages]
    summary = {
        "scenario": scenario.name, "family": scenario.family, "policy": policy.name,
        "survived": not environment.brownout and environment.t == scenario.horizon,
        "tasks": environment.tasks,
        "successful_steps": sum(not item["outcome"]["brownout"] for item in trace),
        "attempted_steps": environment.t, "final_energy": environment.energy,
        "charges": sum(item["decision"]["action"] == "charge" for item in trace),
        "one_step_energy_mae": sum(errors) / len(errors),
        "initial_supply_forecast_error_rate": (
            sum(abs(a - f) for a, f in zip(scenario.actual_supply[1:], scenario.forecast_supply[1:]))
            / max(1, scenario.horizon - 1)),
        "model_states": sum(item["decision"]["model_states"] for item in trace),
        "outage_entry_energy": outage_entry_energy,
    }
    return {"summary": summary, "trace": trace}


def forecast_intervention():
    """Same agent, state, current supply and model; only future forecast differs."""
    model = ModelSpec()
    horizon = 12
    steady = Observation(0, horizon, 8, 1, (1,) * horizon)
    outage = Observation(0, horizon, 8, 1, (1,) + (0,) * 9 + (1,) * 2)
    policy = AnticipatoryPolicy(model)
    return {
        "description": "Only the future public forecast is intervened on; no environment is run.",
        "steady_observation": asdict(steady),
        "outage_observation": asdict(outage),
        "steady_decision": decision_record(policy.decide(steady)),
        "outage_decision": decision_record(policy.decide(outage)),
    }


def aggregate(episodes):
    result = []
    families = ["all"] + sorted({e["summary"]["family"] for e in episodes})
    for family in families:
        for policy in (p.name for p in policies(ModelSpec())):
            rows = [e["summary"] for e in episodes
                    if e["summary"]["policy"] == policy
                    and (family == "all" or e["summary"]["family"] == family)]
            result.append({
                "family": family, "policy": policy, "episodes": len(rows),
                "survived": sum(r["survived"] for r in rows),
                "tasks": sum(r["tasks"] for r in rows),
                "successful_steps": sum(r["successful_steps"] for r in rows),
                "mean_energy_mae": sum(r["one_step_energy_mae"] for r in rows) / len(rows),
                "mean_initial_supply_forecast_error_rate": (
                    sum(r["initial_supply_forecast_error_rate"] for r in rows) / len(rows)),
                "model_states": sum(r["model_states"] for r in rows),
            })
    return result


def report(summary, intervention, provenance):
    lines = [
        "# Anticipatory agents — first experiment", "",
        "These are deterministic, hand-designed diagnostic cases, not a sample of real agents or environments. "
        "There is no training, LLM, network call, or measured claim about consciousness or Rosenian closure.", "",
        "## Results", "",
        "Tasks are units of simulated work. Survival means completing the entire 24-step episode without "
        "a brownout. The planner prioritizes survival and uptime before productivity; inspect both columns.", "",
        "| Case family | Policy | Survived / episodes | Work completed | Successful steps | Energy prediction MAE | Supply forecast error |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in summary:
        lines.append(f"| {row['family']} | {row['policy']} | {row['survived']}/{row['episodes']} | "
                     f"{row['tasks']} | {row['successful_steps']} | {row['mean_energy_mae']:.3f} | "
                     f"{row['mean_initial_supply_forecast_error_rate']:.3f} |")
    lines += ["", "## Direct intervention on the forecast", "",
              "With the same current energy (8), current supply (on), model and controller, only the "
              "future forecast changes:", "",
              f"- Supply remains on: **{intervention['steady_decision']['action']}**.",
              f"- Nine steps without supply are forecast next: **{intervention['outage_decision']['action']}**.",
              "", "This establishes a causal dependence of the implemented decision on the forecast in this fixture. "
              "It does not demonstrate general intelligence or subjective experience.", "",
              "## Interpretation limits", "",
              "- The two threshold controllers are transparent baselines, not optimal reactive policies.",
              "- The persistence planner uses the same optimization algorithm as the forecast planner, "
              "but extrapolates current supply. It is still an anticipatory controller.",
              "- Forecast supply is an explicit input provided equally to every policy. Actual future supply "
              "and changed work costs are not exposed through the observation.",
              "- The transition model is supplied by the experimenter. This version does not learn a self-model "
              "or repair any component.",
              "- The cost-shift family deliberately breaks the supplied model. One-step energy errors are "
              "diagnostic of this mismatch; they are not a complete forecast-accuracy measure.",
              "- Supply forecast error is the fraction of incorrect future supply entries in the initial public "
              "forecast (steps 1–23, equal weights), scored against the exogenous schedule even if an agent stops "
              "early. This input-quality metric is the same for every policy on a case; it is not the accuracy "
              "of the persistence planner's substituted forecast. Current supply is observed accurately, so "
              "future forecast errors need not cause one-step energy errors.",
              "- Exact planning receives more computation than the threshold baselines. This is a mechanism "
              "demonstration, not a compute-matched performance claim. The two planners share their algorithm "
              "and horizon; evaluated state counts are recorded.",
              "- Episodes have a known finite end. The planner may spend stored energy near that end.",
              "- No statistical significance or broad generalization is claimed for this designed battery.",
              "", "## Reproduction", "", "```bash", "python3 -m unittest discover -s tests -v",
              "python3 -m anticipatory_agents --output results", "```", "",
              "See `episodes.json` for complete observations, predictions, plans, actions and outcomes; "
              "`scenarios.json` for the actual and advertised schedules; `summary.csv` for per-episode metrics.", "",
              f"Source-and-plan SHA-256: `{provenance['source_digest']}`.",
              "Individual source hashes are recorded in `provenance.json`. No wall-clock timestamps or "
              "random seeds influence this deterministic experiment.", ""]
    return "\n".join(lines)


def run(output: Path):
    output.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    source_files = sorted((root / "anticipatory_agents").glob("*.py")) + [root / "experiment_plan.json"]
    hashes = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in source_files}
    provenance = {"source_files": hashes,
                  "source_digest": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
                  "python_requirement": ">=3.10", "external_dependencies": [], "randomness": "none"}
    scenarios = battery()
    episodes = [run_episode(scenario, policy)
                for scenario in scenarios for policy in policies(scenario.model)]
    intervention = forecast_intervention()
    summary = aggregate(episodes)
    files = {
        "scenarios.json": [asdict(s) for s in scenarios], "episodes.json": episodes,
        "aggregate.json": summary, "forecast_intervention.json": intervention,
        "provenance.json": provenance,
    }
    for name, data in files.items():
        (output / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        rows = [episode["summary"] for episode in episodes]
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / "report.md").write_text(report(summary, intervention, provenance), encoding="utf-8")
    return {"cases": len(scenarios), "episodes": len(episodes), "source_digest": provenance["source_digest"],
            "aggregate": summary, "intervention": {
                "steady": intervention["steady_decision"]["action"],
                "outage": intervention["outage_decision"]["action"]}}
