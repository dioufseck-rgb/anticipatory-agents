"""Audit actual v0.18 frontier recordings without issuing new policy decisions."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents.serialization import read_json, write_json
from studies.navigation_v018 import require_freeze
from studies.navigation_v018_frontier_audit import audit_session


def build(studies=("ladder","cue"), output=None):
    freezes, rows = {}, []
    for study in studies:
        if study not in ("ladder","cue"):
            raise ValueError("only ladder and cue use frontier disclosure")
        freezes[study] = require_freeze(study)
        manifest = read_json(ROOT/f"runs/v018/{study}/study.json")
        for assignment in manifest["sessions"]:
            try:
                result = audit_session(ROOT/assignment["session"])
            except (ValueError,TypeError,KeyError,OSError,AssertionError) as error:
                result = {"session": assignment["session"], "passed": False,
                          "audit_error": type(error).__name__+": "+str(error)}
            rows.append({**result,"study":study,"condition":assignment["condition"],
                         "replicate":assignment["replicate"],"session":assignment["session"]})
    payload = {"schema":"navigation-v0.18-disclosure-audit", "created_utc":datetime.now(timezone.utc).isoformat(),
               "status":"passed" if all(row["passed"] for row in rows) else "failed",
               "source_freezes":freezes,"episodes":len(rows),"runs":rows,
               "complete_sessions":sum(row.get("session_complete",False) for row in rows),
               "new_policy_runs":0,"new_llm_decisions":0,
               "scope":"Every retained response, including rejections, under fixed-action hidden-stake and focal-bit counterfactuals."}
    target = ROOT/"validation/v018-disclosure-prefixes.json" if output is None else Path(output)
    write_json(target,payload)
    return payload


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study",action="append",choices=("ladder","cue"))
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    result=build(tuple(args.study or ("ladder","cue")),args.output)
    print(json.dumps({k:v for k,v in result.items() if k != "runs"},indent=2))
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
