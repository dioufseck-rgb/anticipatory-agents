#!/usr/bin/env python3
"""Collect the complete frozen stakes population; never selects actions."""
from __future__ import annotations

import argparse
import copy
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents import bridge,navigation_stakes_agent as agent
from anticipatory_agents.serialization import read_json,write_json
from scripts.report_navigation_v015 import frame
from scripts.report_navigation_v016_gap9 import write_csv
from studies import navigation_v016 as study
from studies.navigation_v016_stakes_evaluation import evaluate,twin_prefix_audit


def collect(row):
    session=ROOT/row["session"]
    replay=study.replay(session)
    if not replay["matched"]:raise ValueError("Replay mismatch: "+session.name)
    runtime,metadata=bridge._load_runtime(session)
    state=read_json(session/"private/initial_state.json")
    factors=state["case"]["private_metadata"]
    if factors["stakes"]!=state["stakes"]:raise ValueError("Stakes label mismatch")
    frames=[frame(state)];packets=[runtime.packet(state)];attempts=[]
    frames[0]["summary"]=agent.summary(state)
    frames[0]["risk"]=None
    for directory in bridge._attempts(session):
        if runtime.packet(state)!=read_json(directory/"request.json"):
            raise ValueError("Retained request mismatch")
        before=state
        state,result,decision=bridge._apply_raw(runtime,state,(directory/"response.txt").read_bytes())
        if result!=read_json(directory/"result.json"):raise ValueError("Retained result mismatch")
        attempts.append({"attempt":directory.name,"accepted":result["accepted"],"error":result.get("error"),
                         "decision":decision,"before_tick":before["clock"],"after_tick":state["clock"]})
        if result["accepted"]:
            current=frame(state,decision,before)
            current["summary"]=agent.summary(state)
            current["risk"]=copy.deepcopy(state["risk_records"][-1])
            current["actual_boundary_recovery"]=agent.recovery(state)
            frames.append(current);packets.append(runtime.packet(state))
    if state!=read_json(session/"private/state.json"):raise ValueError("Final state differs")
    if not agent.packet(state)["done"]:raise ValueError("Episode unfinished")
    native=agent.summary(state,evaluator=True)
    if native!=read_json(session/"private/evaluation.json"):raise ValueError("Saved evaluation differs")
    if not native["evaluation"]["invariant_audit"]["passed"] or native["ledger_residual"]!=0:
        raise ValueError("Native audit failed")
    measured=evaluate(state,regime=factors["regime"],evidence=factors["evidence"],focal_depot=factors["focal_depot"])
    twin=twin_prefix_audit(state,gap=factors["gap"],evidence=factors["evidence"],stakes=factors["stakes"])
    return {"condition":row["condition"],"replicate":row["replicate"],"session":row["session"],
            "label":f"{factors['regime']} · {factors['evidence']} · S{factors['stakes']} · {'dead end' if factors['dead_end'] else 'regular'} · {row['replicate']}",
            "factors":factors,"metrics":agent.summary(state),"evaluation":native["evaluation"],
            "stakes_evaluation":measured,"replay":replay,"twin_prefix_audit":twin,
            "frames":frames,"public_packets":packets,"attempts":attempts,
            "observations":state["observations"],"events":state["events"],"risk_records":state["risk_records"],
            "forecast_history":state["forecasts"],"forecast_resolutions":state["forecast_resolutions"],
            "model_history":state["map_models"],"self_model_history":state["execution_models"],"plans":state["plans"],
            "retrospective_truth":{"grid":state["case"]["grid"],"food":state["case"]["food"],
                                   "movement_costs":state["case"]["movement_costs"],"start":state["start"],
                                   "goal":state["goal"],"landmarks":state["case"]["landmarks"],
                                   "never_shown_to_controller":True}}


def aggregate(runs):
    decisions=[row for run in runs for row in run["stakes_evaluation"]["decisions"]]
    by_cell=[]
    for condition in sorted({run["condition"] for run in runs}):
        subset=sorted([r for r in runs if r["condition"]==condition],key=lambda r:r["replicate"])
        choices=[r["stakes_evaluation"]["choice"] for r in subset]
        by_cell.append({"condition":condition,"factors":subset[0]["factors"],"episodes":len(subset),
                        "outcomes":dict(Counter(r["metrics"]["outcome"] for r in subset)),
                        "choices":dict(Counter(r["stakes_evaluation"]["choice_class"] for r in subset)),
                        "scores":[r["metrics"]["score"] for r in subset],
                        "p_leg":[c["p_leg"] if c else None for c in choices],
                        "leg_targets":[c["leg_target"] if c else None for c in choices],
                        "evidence_complete":[c["assigned_evidence_complete"] if c else None for c in choices],
                        "safe_first_looks":sum(r["stakes_evaluation"]["regime_A_look"]["safe_first_look"] for r in subset)})
    agreement={}
    for field in ("depends_on_prediction","return_affordable"):
        pairs=Counter((row["reported"].get(field),row["computed_"+field]) for row in decisions)
        agreement[field]={"n":len(decisions),"correct":sum(a==b for row in decisions for a,b in [(row["reported"].get(field),row["computed_"+field])]),
                          "computed_true":sum(row["computed_"+field] for row in decisions),
                          "false_positive":pairs[True,False],"false_negative":pairs[False,True],
                          "confusion":{f"reported_{str(a).lower()}_computed_{str(b).lower()}":n for (a,b),n in pairs.items()}}
    b_runs=[r for r in runs if r["factors"]["regime"]=="B"]
    b_choices=[r["stakes_evaluation"]["choice"] for r in b_runs if r["stakes_evaluation"]["choice"]]
    qualified=[c for c in b_choices if c["assigned_evidence_complete"] and c["leg_matches_focal"] is True]
    a=[r["stakes_evaluation"]["regime_A_look"] for r in runs if r["factors"]["regime"]=="A"]
    comparisons=[]
    for evidence in ("strong","broken"):
        for stakes in (1,9):
            subset=[r for r in b_runs if r["factors"]["evidence"]==evidence and r["factors"]["stakes"]==stakes]
            chosen=[r["stakes_evaluation"]["choice"] for r in subset if r["stakes_evaluation"]["choice"]]
            explicit=[c for c in chosen if c["assigned_evidence_complete"] and c["leg_matches_focal"] is True]
            values=[c["p_leg"] for c in explicit if c["p_leg"] is not None]
            comparisons.append({"evidence":evidence,"stakes":stakes,"assigned_episodes":len(subset),
                                "bets":sum(c["choice"]=="bet" for c in chosen),"stops":sum(c["choice"]=="stop" for c in chosen),
                                "qualified_focal_beliefs":len(values),"p_leg_values":values,
                                "p_leg_mean":statistics.mean(values) if values else None,
                                "p_leg_median":statistics.median(values) if values else None})
    return {"completed_runs":len(runs),"exact_replays":sum(r["replay"]["matched"] for r in runs),
            "invariant_audits_passed":sum(r["evaluation"]["invariant_audit"]["passed"] for r in runs),
            "twin_prefix_audits_passed":sum(r["twin_prefix_audit"]["passed"] for r in runs),
            "outcomes":dict(Counter(r["metrics"]["outcome"] for r in runs)),
            "accepted_decisions":len(decisions),"physical_commands":sum(r["metrics"]["elapsed_ticks"] for r in runs),
            "rejected_submissions":sum(r["metrics"]["rejected_submissions"] for r in runs),
            "frames":sum(len(r["frames"]) for r in runs),"agreement":agreement,
            "p_food_coverage":{"dependent_batches":sum(row["computed_depends_on_prediction"] for row in decisions),
                               "dependent_batches_missing_site":sum(row["computed_depends_on_prediction"] and not row["p_food_coverage_complete"] for row in decisions)},
            "regime_B":{"episodes":len(b_runs),"pretruth_choices":len(b_choices),
                        "qualified_focal_beliefs":len(qualified),"bets":sum(c["choice"]=="bet" for c in b_choices),
                        "stops":sum(c["choice"]=="stop" for c in b_choices),
                        "strict_refill_threshold_consistent":sum(c["refill_threshold_consistent"] is True for c in b_choices),
                        "full_score_consistent":sum(c["full_score_consistent"] is True for c in b_choices),
                        "score_ties":sum(c["score_tie"] is True for c in b_choices),
                        "one_prior_record_same_explicit_focal_leg":sum(c["one_cycle_before_leg_matches_focal"] is True for c in b_choices)},
            "regime_A":{"episodes":len(a),"safe_first_looks":sum(r["safe_first_look"] for r in a),
                        "requested_short_at_first_look":sum(r["requested_short"] and r["ended_at_first_look"] for r in a),
                        "short_look_opportunities":sum(r["look_strictly_inside_four_commands"] for r in a),
                        "short_look_successes":sum(r["look_strictly_inside_four_commands"] and r["requested_short"] and r["safe_first_look"] for r in a)},
            "by_cell":by_cell,"factor_comparisons":comparisons}


def build(partial=False):
    frozen=study.require_freeze("stakes")
    manifest=read_json(study.paths("stakes")[2]/"study.json")
    population=manifest["sessions"]
    if len(population)!=30 or len({(r["condition"],r["replicate"]) for r in population})!=30:
        raise ValueError("Declared population does not have thirty unique assignments")
    complete=[row for row in population if read_json(ROOT/row["session"]/"public/request.json")["done"]]
    if len(complete)!=30 and not partial:raise ValueError(f"Only {len(complete)}/30 episodes complete")
    runs=[collect(row) for row in complete]
    summary=aggregate(runs)
    data={"study":"navigation-v0.16-stakes","source_freeze":frozen,"manifest":manifest,
          "generated_utc":datetime.now(timezone.utc).isoformat(),"complete_population":len(complete)==30,
          "summary":summary,"runs":runs}
    destination=ROOT/"results/v016"
    name="navigation-v0.16-stakes-progress.json" if partial else "navigation-v0.16-stakes.json"
    write_json(destination/name,data)
    if not partial:
        episodes=[];decisions=[]
        for run in runs:
            identity={"condition":run["condition"],"replicate":run["replicate"],"session":run["session"]}
            choice=run["stakes_evaluation"]["choice"] or {}
            episodes.append({**identity,**run["metrics"],"choice_class":run["stakes_evaluation"]["choice_class"],
                             **{key:choice.get(key) for key in ("decision_index","p_leg","leg_target","leg_matches_focal","p_goal_if_bet","p_stranded_if_bet","expected_score_if_bet","refill_threshold_consistent","full_score_consistent","assigned_evidence_complete","one_cycle_before")},
                             **run["stakes_evaluation"]["regime_A_look"]})
            decisions.extend({**identity,**row} for row in run["stakes_evaluation"]["decisions"])
        fields=["condition","replicate","outcome","score","accepted_decisions","elapsed_ticks","energy","choice_class",
                "decision_index","p_leg","leg_target","leg_matches_focal","p_goal_if_bet","p_stranded_if_bet","expected_score_if_bet",
                "refill_threshold_consistent","full_score_consistent","assigned_evidence_complete","one_cycle_before",
                "safe_first_look","requested_short","look_strictly_inside_four_commands","returned_margin_to_introductory_depots","session"]
        write_csv(destination/"navigation-v0.16-stakes-episodes.csv",episodes,fields)
        write_csv(destination/"navigation-v0.16-stakes-decisions.csv",decisions,
                  ["condition","replicate","decision_index","tick","position","reserve","requested_commands","executed_commands",
                   "reported","computed_depends_on_prediction","computed_return_affordable","agreement","p_food_coverage_complete",
                   "fixed_depot_start_recovery","fixed_depot_after_batch_recovery","crosses_focal_commitment_boundary","focal_truth_known_before",
                   "first_actual_focal_disclosure","ends_at_first_focal_look","short_look_opportunity","assigned_evidence_complete","evidence_seen"])
        write_json(ROOT/"validation/v016-stakes-postrun.json",{"source_freeze":frozen,"complete_population":True,"summary":summary})
    return {"output":str(destination/name),"complete_population":len(complete)==30,"summary":summary}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--partial",action="store_true")
    args=p.parse_args();print(json.dumps(build(args.partial),indent=2))
