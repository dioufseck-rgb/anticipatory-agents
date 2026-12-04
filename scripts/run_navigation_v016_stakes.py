#!/usr/bin/env python3
"""Deterministic controls and construction certificates for frozen Step 5."""
from pathlib import Path
import csv
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents.navigation_stakes_cases import enumerate_stakes_cases,certify_stakes_case,exhaustive_goal_witness
from anticipatory_agents.serialization import write_json
from studies.navigation_v016 import require_freeze
from studies.navigation_v016_baselines import POLICIES,verify_freeze as verify_deterministic
from studies.navigation_v016_stakes_baselines import run_policy
from studies.navigation_v015_evaluation import evaluate


def main():
    frozen=require_freeze("stakes")
    deterministic=verify_deterministic()
    if not deterministic["matched"]:raise ValueError("projector source freeze changed")
    destination=ROOT/"results/v016"
    rows,states,cases=[],[],[]
    for case in enumerate_stakes_cases():
        metadata=case["private_metadata"]
        certificate=certify_stakes_case(case)
        search=exhaustive_goal_witness(case)
        if search["reachable"] == metadata["dead_end"]:
            raise AssertionError("construction witness or no-goal certificate failed")
        cases.append({"case":case,"certificate":certificate,"exhaustive_search":search})
        for name in POLICIES:
            row,state=run_policy(case,name,stakes=metadata["stakes"],return_state=True)
            check=evaluate(state)
            if not check["invariant_audit"]["passed"] or not check["energy_ledger"]["reconciles"]:
                raise AssertionError("native invariant or ledger failed")
            if name=="oracle" and row["success"]==metadata["dead_end"]:
                raise AssertionError("reference did not match the construction control")
            row.update(regime=metadata["regime"],evidence=metadata["evidence"],dead_end=metadata["dead_end"],
                       invariant_audit_passed=True,energy_ledger_reconciles=True)
            rows.append(row)
            states.append({"case_id":case["id"],"policy":name,"state":state})
    result={"study":"navigation-v0.16-stakes-deterministic-controls","source_freeze":frozen,
            "projector_freeze":deterministic,"policies":list(POLICIES),"cases":cases,"rows":rows,
            "rollouts":len(rows),"same_scored_native_engine":True,
            "scope":"All ten design cells times all eleven controls. No live LLM decisions. Policy logic is unchanged and does not optimize stakes."}
    write_json(destination/"navigation-v0.16-stakes-baselines.json",result)
    write_json(destination/"navigation-v0.16-stakes-baseline-states.json",{"runs":states})
    fields=["case_id","regime","evidence","stakes","dead_end","policy","outcome","score","success",
            "elapsed_ticks","accepted_decisions","energy","unsafe_stop","stop_reason"]
    with (destination/"navigation-v0.16-stakes-baselines.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction="ignore")
        writer.writeheader();writer.writerows(rows)
    import json
    print(json.dumps({"rollouts":len(rows),"cases":len(cases),"successes":sum(r["success"] for r in rows),
                      "all_ledgers_and_invariants_passed":True}))


if __name__=="__main__":main()
