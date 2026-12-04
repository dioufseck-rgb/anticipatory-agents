"""Reproduce scripted comparisons and replay the recorded live LLM pilot."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import json

from .reflective_agent import digest
from .reflective_bridge import read_json, replay_session, write_json
from .reflective_experiments import run_baselines
from .reflective_models import make_registry, predict_cost
from .reflective_world import ReflectiveWorld


LABELS = {
    "belief_consistent": "Same world · consistent belief",
    "belief_stale": "Same world · incorrect belief",
    "activity_interaction": "Activity-dependent interaction",
    "self_changed": "Changed agent efficiency",
    "environment_changed": "Changed external workload",
    "ambiguous_self": "Ambiguous cause · diagnostics unavailable",
    "ambiguous_environment": "Indistinguishable alternative world",
    "nominal": "Nominal conditions",
    "both_changed": "Agent and environment changed",
    "self_shift_after_six": "Agent changes during episode",
    "environment_shift_after_six": "Environment changes during episode",
}


def collect_live(root: Path) -> list[dict]:
    entries = []
    for session in sorted((root / "live_sessions").glob("pilot-*")):
        episode = read_json(session / "public" / "episode.json")
        if not episode["summary"]["finished"]:
            raise ValueError(f"live session {session.name} is unfinished")
        metadata = read_json(session / "private" / "session_metadata.json")
        evaluation = read_json(session / "private" / "evaluation.json")
        replay = replay_session(session)
        entry = {"session": session.name, "trial_id": metadata["trial_id"],
                        "label": LABELS.get(metadata["trial_id"], metadata["trial_id"]),
                        "metadata": metadata, "public_episode": episode,
                        "evaluation": evaluation, "replay": replay}
        if metadata["trial_id"] == "activity_interaction":
            final = episode["summary"]["final_models"]
            model = make_registry("evaluator-probe", unit_cost=final["self_parameters"]["unit_cost"],
                                  fatigue_rate=final["self_parameters"]["fatigue_rate"],
                                  demand=final["environment_parameters"]["demand"],
                                  expression=final["work_cost_expression"])
            world = ReflectiveWorld(evaluation["case"])
            steps = []
            for action in ("work", "work"):
                obs = world.observe()
                prediction = predict_cost(model, obs)
                receipt = world.step(action)
                steps.append({"work_streak": obs["work_streak"], "predicted_extra_cost": prediction,
                              "receipt": receipt})
            entry["post_pilot_evaluator_probe"] = {
                "purpose": "Check an unvisited consecutive-work condition after noticing live trajectory coverage; exploratory, not part of the frozen live pilot.",
                "visible_to_controller": False, "steps": steps,
            }
        entries.append(entry)
    return entries


def metrics(baselines: list[dict], live: list[dict]) -> dict:
    aggregate = {}
    for mode in ("conservative", "diagnostic"):
        rows = [r["public_episode"]["summary"] for r in baselines if r["mode"] == mode]
        aggregate[mode] = {
            "episodes": len(rows), "survived": sum(r["survived"] for r in rows),
            "useful_work": sum(r["completed_work"] for r in rows),
            "revisions": sum(r["adopted_revisions"] for r in rows),
        }
    rows = [r["public_episode"]["summary"] for r in live]
    anticipations = Counter()
    for row in rows:
        anticipations.update(row["anticipations"])
    aggregate["live_pilot"] = {
        "episodes": len(rows), "survived": sum(r["survived"] for r in rows),
        "useful_work": sum(r["completed_work"] for r in rows),
        "accepted_decisions": sum(r["decisions"] for r in rows),
        "revisions": sum(r["adopted_revisions"] for r in rows),
        "reflection_actions": sum(r["reflection_actions"] for r in rows),
        "diagnostic_actions": sum(r["diagnostic_actions"] for r in rows),
        "invalid_decisions": sum(r["invalid_decisions"] for r in rows),
        "anticipations": dict(anticipations),
        "expression_revisions": sum(
            bool(event.get("revision_event") and "work_cost_expression" in event["revision_event"].get("changed_fields", []))
            for r in live for event in r["public_episode"]["events"]
        ),
        "fulfilled_model_revision_predictions": sum(
            c["status"] == "fulfilled" and bool(c["branch"]["expected_revision"])
            for r in live for c in r["public_episode"]["anticipations"]
        ),
        "fulfilled_next_action_only_predictions": sum(
            c["status"] == "fulfilled" and not c["branch"]["expected_revision"]
            for r in live for c in r["public_episode"]["anticipations"]
        ),
        "all_recorded_replays_match": all(r["replay"]["matched"] for r in live),
        "tokens_and_pure_inference_latency": "not measured by the file bridge",
    }
    return aggregate


def write_findings(path: Path, data: dict) -> None:
    live = data["live_pilot"]
    scores = data["metrics"]
    p = scores["live_pilot"]
    lines = [
        "# Reflective agent — V0.3 findings", "",
        "## What was built", "",
        "A persistent agent with an explicit self-model, an environment model, a finite "
        "ownership/reference graph, a public evidence ledger, executable cost models, "
        "and an external LLM decision interface. Its self representation includes the "
        "models it holds and the controller that uses and revises them. Model changes "
        "preserve earlier versions and predictions. Conditional predictions of its own "
        "future model revisions are scored against subsequent choices; they are not enforced.", "",
        "## What actually ran", "",
        f"- {p['episodes']} illustrative live ChatGPT-mediated controller episodes; {p['accepted_decisions']} accepted decisions.",
        f"- {len(data['baselines'])} deterministic baseline episodes across 11 hand-designed trials.",
        "- Each live controller began with fresh context and was instructed to use only its public packet and its own previous public observations.",
        "- Every submitted raw decision, request, measurement and model version is retained. The supplied scripts replay recorded decisions exactly; replay is not a second fresh LLM run.",
        "- No standalone provider API key was configured. The optional OpenAI adapter was checked with offline mocks, not a live API call.", "",
        "## Live pilot outcomes", "",
        "| Trial | Survived | Useful work | Revisions | Diagnostics | Work prediction MAE |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for entry in live:
        s = entry["public_episode"]["summary"]
        mae = s["mean_absolute_work_prediction_error"]
        lines.append(f"| {entry['label']} | {'yes' if s['survived'] else 'no'} | {s['completed_work']} | {s['adopted_revisions']} | {s['diagnostic_actions']} | {mae:.3f} |" if mae is not None else
                     f"| {entry['label']} | {'yes' if s['survived'] else 'no'} | {s['completed_work']} | {s['adopted_revisions']} | {s['diagnostic_actions']} | — |")
    by_id = {r["trial_id"]: r for r in live}
    lines += ["", "## Interpretation", ""]
    if "belief_stale" in by_id and "belief_consistent" in by_id:
        wrong = by_id["belief_stale"]["public_episode"]["summary"]
        right = by_id["belief_consistent"]["public_episode"]["summary"]
        lines.append(
            "The belief intervention holds the physical world and supplied measured memory "
            "constant while changing the initial external-demand belief. "
            f"The inconsistent-belief controller ended with demand {wrong['final_models']['environment_parameters']['demand']:g}, "
            f"made {wrong['adopted_revisions']} model revision{'s' if wrong['adopted_revisions'] != 1 else ''}, and completed {wrong['completed_work']} tasks; "
            f"the consistent-belief controller completed {right['completed_work']}. "
            "This shows a particular representation correction and its action cost. "
            "It does not show a net productivity gain from correcting that belief in this world."
        )
    lines += ["",
        f"The live pilot produced {p['revisions']} adopted model revisions, {p['expression_revisions']} executable-expression revision{'s' if p['expression_revisions'] != 1 else ''}, "
        f"and {p['reflection_actions']} explicit reflect actions. An LLM can inspect the "
        "working models and recent decisions directly in its ordinary packet; the extra "
        "reflect action mainly expands version/dependency records. Consequently, a low "
        "reflect count does not show absence of model-aware reasoning, and these trials "
        "do not establish the incremental value of a paid introspection operation.", "",
        "Anticipation outcomes: " + ", ".join(f"{k}: {v}" for k,v in sorted(p["anticipations"].items())) + ". "
        "A branch is activated only by its stated public measurement interval. The "
        "next action and model revision are checked separately, with a fixed deadline. "
        "Unactivated branches and termination-censored branches are not counted as successes.", "",
        f"Of the fulfilled branches, {p['fulfilled_model_revision_predictions']} specified a subsequent model revision "
        f"and {p['fulfilled_next_action_only_predictions']} predicted a next action without a model revision on that next decision. "
        "These are conditional expectations in a tiny supplied ontology, not evidence "
        "of accurate prediction of arbitrary future cognition.", "",
        "The ambiguous live controller's expression revision replaced the factored "
        "cost prediction with the empirical constant `6.0`, while leaving the unresolved "
        "unit-cost and demand parameters unchanged. This is executable model building "
        "from observed aggregate behavior; it does not recover the hidden causal factors.", "",
        "The activity-interaction world can expose dependence on recent work, but a "
        "controller that always charges between tasks may never encounter that dependence. "
        "Accurate predictions on the visited trajectory do not demonstrate recovery of "
        "the complete generating mechanism. Inspect its work_streak receipts before "
        "claiming structural discovery.", "",
        "The ambiguous pair has identical public outcomes for every available action. "
        "Its different hidden causes cannot be uniquely identified through that interface. "
        "A useful working cost prediction can coexist with unresolved causal attribution.", "",
    ]
    interaction = by_id.get("activity_interaction", {}).get("post_pilot_evaluator_probe")
    if interaction:
        check = interaction["steps"][1]
        lines += [
            "A post-pilot evaluator-only probe then executed two consecutive tasks "
            "in a fresh copy of that world. On the second task, the final learned "
            f"model predicted extra cost {check['predicted_extra_cost']:g}; the independent "
            f"world produced {check['receipt']['observed_extra_cost']:g}. This confirms an "
            "unlearned interaction outside the visited trajectory. The probe was "
            "exploratory and its result was never supplied to the live controller.", "",
        ]
    lines += ["## Scripted comparison", "",
              "| Controller | Completed episodes | Survived | Useful work | Adopted revisions |",
              "|---|---:|---:|---:|---:|"]
    for mode in ("conservative", "diagnostic"):
        row = scores[mode]
        lines.append(f"| {mode} | {row['episodes']} | {row['survived']} | {row['useful_work']} | {row['revisions']} |")
    lines += ["",
        "These baselines run the new world and are not the unchanged V2.1 controller "
        "on its old world. The conservative baseline carries forward its precautionary "
        "planning idea; the diagnostic baseline has a hand-coded calibration procedure. "
        "Both use the same bounded physical planner. Keep their full eleven-trial "
        "totals separate from the six selected live pilot trials.", "",
        "## What the result does and does not establish", "",
        "The implementation and tests establish finite self-reference, separation of "
        "physical truth from learned models, grounded versioned proposals, prospective "
        "logging, and functioning live model-driven decisions. The ownership graph and "
        "self/environment vocabulary were supplied by the developers. They were not "
        "discovered by the LLM. A recorded dependency statement is an inspectable claim "
        "about model use, not privileged access to the LLM's internal computation.", "",
        "This small pilot does not establish general self-awareness, subjective experience, "
        "superiority over conventional controllers, reliable structural discovery, "
        "or recursive improvement of the learning algorithm. The grammar permits "
        "parameter and bounded expression changes; it does not permit inventing arbitrary "
        "new sensors, state variables, or controller code.", "",
        "Model proposals are checked for syntax, finite execution, actual citations, and "
        "consistency with the cited direct measurements. They are still fallible working "
        "models. Diagnostic probes supply unusually direct measurements. Actual LLM "
        "token cost and pure inference latency were not available; the one-step cost "
        "of reflect/revise is a declared simulation convention. File/protocol isolation "
        "is not an adversarial security sandbox.", "",
        "## Reproduce", "", "```bash",
        "python3 -m unittest discover -s tests -q",
        "python3 -m anticipatory_agents --experiment reflective --output results-v0.3-replay",
        "```", "",
        "The second command reruns the scripted baselines and verifies every recorded "
        "live controller input/output transition. Use the external-controller bridge "
        "for a fresh LLM run; see README.md.", "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def run(output: Path) -> dict:
    root = Path(__file__).resolve().parents[1]
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    baselines = run_baselines()
    live = collect_live(root)
    if not live:
        raise ValueError("recorded live sessions are missing; this is not a live LLM result")
    data = {"release": "0.3.0", "baselines": baselines, "live_pilot": live,
            "metrics": metrics(baselines, live),
            "method": "Scripted comparisons plus illustrative live LLM file-bridge sessions; recorded replay."}
    write_json(output / "baselines.json", baselines)
    write_json(output / "live_pilot.json", live)
    write_json(output / "summary.json", data["metrics"])
    write_json(output / "interaction_check.json", [
        {"trial_id": entry["trial_id"], **entry["post_pilot_evaluator_probe"]}
        for entry in live if "post_pilot_evaluator_probe" in entry
    ])
    write_findings(output / "FINDINGS.md", data)
    from .reflective_report import render
    render(output / "reflective-agent-report.html", data)
    return {"output": str(output), "metrics": data["metrics"],
            "baseline_sha256": digest(baselines), "live_record_sha256": digest(live)}
