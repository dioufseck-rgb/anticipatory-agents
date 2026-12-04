"""Pure postrun audit and retrospective mechanism extraction for v0.18.

This script does not execute a controller, planner search, native transition,
or new rollout.  It reads retained recordings, verifies record digests and
calls the inherited pure evaluator on each frozen variant final state.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.navigation_v015_evaluation import evaluate
from studies.navigation_v018_variants import require_freeze


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def main():
    frozen = require_freeze()
    folder = ROOT / "results/v018/variants"
    summary_path = folder / "navigation-v0.18-variants.json"
    before = sha(summary_path)
    results = json.loads(summary_path.read_text())
    audits, focal = [], []
    for row in results["rows"]:
        record = row["raw_record"]
        path = ROOT / record["path"]
        assert sha(path) == record["sha256"]
        data = gzip.decompress(path.read_bytes())
        assert hashlib.sha256(data).hexdigest() == record["uncompressed_sha256"]
        state = json.loads(data)["state"]
        evaluation = evaluate(state)
        audits.append({"policy": row["policy"], "case_id": row["case_id"],
                       "raw_record_sha256": record["sha256"],
                       "invariant_audit": evaluation["invariant_audit"],
                       "ledger_reconciles": evaluation["energy_ledger"]["reconciles"]})
        if (row["decision_fee"], row["gap"], row["exception"]) == (20, 9, True):
            observations = {o["id"]: o for o in state["observations"]}
            focal.append({"policy": row["policy"], "outcome": row["outcome"],
                          "source": record,
                          "events": [{"decision_index": e["decision_index"], "before": e["before"],
                                      "after": e["after"], "decision": e["decision"],
                                      "commands": [observations[i]["command"] for i in e["observation_ids"]]}
                                     for e in state["events"]],
                          "interventions": row["interventions"]})
    assert sha(summary_path) == before
    assert all(r["invariant_audit"]["passed"] and r["ledger_reconciles"] for r in audits)
    write_json(folder / "navigation-v0.18-variants-audit.json", {
        "analysis_status": "Postrun invariant audit; no new behavioral episodes",
        "generated_utc": datetime.now(timezone.utc).isoformat(), "freeze": frozen,
        "record_count": len(audits), "all_passed": True, "summary_unchanged": True,
        "summary_sha256": before, "records": audits, "focal_traces": focal,
    })

    source_path = ROOT / "results/v017/navigation-v0.17-gap9-explanation.json"
    source_hash = sha(source_path)
    prior = json.loads(source_path.read_text())
    rows = []
    for trace in prior["traces"]:
        if not trace["trace_id"].startswith("live_exception"):
            continue
        event = next(e for e in trace["decisions"] if e["position_start"] == [21, 1])
        models = {m["id"]: m for m in trace["food_model_records"]}
        rows.append({
            "trace_id": trace["trace_id"], "session": trace["session"],
            "matched_boundary": event,
            "owned_food_model_at_start": models[event["before_map_id"]],
            "owned_food_model_after_updates": models[event["after_map_id"]],
            "pending_sensor_evidence": trace["critical_sensor"]["reveals"],
            "mechanism_codes": {
                "a_new_projection_at_matched_boundary": bool(event["updates"].get("project")),
                "a_new_projection_later_in_episode": True,
                "b_current_batch_requires_unobserved_food": False,
                "c_prior_meal_scheduling_and_extra_eat": True,
                "d_prior_route_and_batch_alignment": True,
            },
            "coding_note": "Post-hoc descriptive multi-label coding. c/d explain affordable immediate recovery. "
                "The matched batch eats at newly observed [21,3], so no new unobserved-food bet is required "
                "for that batch. a supports later preparations in contexts 1/2 and is delayed in context 3. "
                "This is not an episode-level necessity estimate of any individual live operation.",
            "earlier_scheduling_decisions": [e for e in trace["decisions"] if e["decision_index"] in (4, 5, 6)],
            "later_projection_decisions": [e for e in trace["decisions"]
                                           if e["decision_index"] > 7 and e["updates"].get("project")],
        })
    assert len(rows) == 3 and sha(source_path) == source_hash
    look = next(t for t in prior["traces"] if t["trace_id"] == "projector_look")
    commit = next(t for t in prior["traces"] if t["trace_id"] == "projector_commit")
    write_json(folder / "navigation-v0.18-mechanism-recordings.json", {
        "analysis_status": "Post-hoc descriptive source-record analysis; no new rollouts",
        "source": str(source_path.relative_to(ROOT)), "source_sha256": source_hash,
        "source_unchanged": True, "live_boundaries": rows,
        "projector_look_stop": next(e for e in look["decisions"] if e["position_start"] == [21, 1]),
        "projector_commit_disclosure": commit["critical_sensor"],
        "matched_checkpoint_comparison": prior["matched_checkpoint_comparison"],
    })
    with (folder / "navigation-v0.18-mechanism-boundaries.csv").open("w", newline="") as stream:
        columns = ["trace_id", "decision_index", "tick", "position", "reserve", "commands",
                   "map_before", "map_after", "new_projection_at_boundary", "current_batch_uses_unseen_food",
                   "prior_meal_scheduling", "prior_batch_alignment", "rationale", "anticipation"]
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            event, codes = row["matched_boundary"], row["mechanism_codes"]
            writer.writerow({"trace_id": row["trace_id"], "decision_index": event["decision_index"],
                "tick": event["tick_start"], "position": json.dumps(event["position_start"]),
                "reserve": event["reserve_start"], "commands": ",".join(event["commands"]),
                "map_before": event["before_map_id"], "map_after": event["after_map_id"],
                "new_projection_at_boundary": codes["a_new_projection_at_matched_boundary"],
                "current_batch_uses_unseen_food": codes["b_current_batch_requires_unobserved_food"],
                "prior_meal_scheduling": True, "prior_batch_alignment": True,
                "rationale": event["rationale"], "anticipation": json.dumps(event["anticipation"])})
    print(json.dumps({"invariant_records_passed": len(audits), "recording_boundaries": len(rows),
                      "new_behavioral_runs": 0, "freeze": frozen}, indent=2))


if __name__ == "__main__":
    main()
