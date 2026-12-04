"""Postrun deterministic reporting; does not alter frozen policies or results."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.navigation_resource_cases import make_case
from studies import navigation_v016_baselines as study


def main():
    out = ROOT / "results/v016"
    ladder = json.loads((out / "navigation-v0.16-projectors.json").read_text())
    sweep = json.loads((out / "navigation-v0.16-fee-gap.json").read_text())
    old = json.loads((ROOT / "results/v015/navigation-v0.15-baselines.json").read_text())
    check = study.verify_freeze()
    assert check["matched"], check
    assert len(ladder["rows"]) == 32 and len(sweep["rows"]) == 672 and len(sweep["cells"]) == 96
    assert all(row["ledger_residual"] == 0 and row["rejected_submissions"] == 0 for row in ladder["rows"] + sweep["rows"])
    metrics = ("success", "outcome", "elapsed_ticks", "accepted_decisions", "energy", "movement_cost", "decision_cost", "meal_gain")
    old_lookup = {(r["gap"], r["exception"], r["policy"]): r for r in old["rows"]}
    old_matches = []
    for row in sweep["rows"]:
        if row["decision_fee"] == 20 and row["policy"] not in study.PROJECTORS:
            before = old_lookup[row["gap"], row["exception"], row["policy"]]
            assert all(before[key] == row[key] for key in metrics), row
            old_matches.append((row["gap"], row["exception"], row["policy"]))
    ladder_lookup = {(r["gap"], r["exception"], r["policy"]): r for r in ladder["rows"]}
    for row in sweep["rows"]:
        if row["decision_fee"] == 20 and row["policy"] in study.PROJECTORS:
            before = ladder_lookup[row["gap"], row["exception"], row["policy"]]
            assert all(before[key] == row[key] for key in metrics), row
    # Preserve the first exports, whose requested 'ticks' field did not exist.
    # All elapsed times were already correct in immutable result JSON.
    originals = out / "initial_exports"
    originals.mkdir(exist_ok=True)
    csv_specs = (
        ("navigation-v0.16-projectors.csv", ladder["rows"],
         ["case_id", "gap", "exception", "policy", "expected_outcome", "outcome", "expected_outcome_matched", "success", "elapsed_ticks", "accepted_decisions", "energy", "movement_cost", "decision_cost", "meals", "ledger_residual"]),
        ("navigation-v0.16-fee-gap-rollouts.csv", sweep["rows"],
         ["decision_fee", "gap", "exception", "policy", "outcome", "success", "elapsed_ticks", "accepted_decisions", "energy", "movement_cost", "decision_cost", "meals", "ledger_residual"]),
    )
    for name, rows, columns in csv_specs:
        if not (originals / name).exists():
            shutil.copy2(out / name, originals / name)
        with (out / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    primary = [cell for cell in sweep["cells"] if cell["separating_region"]]
    strict = [cell for cell in sweep["cells"] if cell["all_preexisting_public_separation"]]
    # Retain exact native traces of the phase-sensitive matched fixtures and
    # gap9 contrast. These are deterministic verification replays of fixed
    # policies, not additional study observations or fresh LLM contexts.
    traces = []
    for gap, exception in ((3, True), (6, False), (6, True), (8, False), (8, True), (9, False), (9, True)):
        for policy in study.PROJECTORS:
            result, state = study.run_policy(make_case(gap=gap, exception=exception), policy, return_state=True)
            original = ladder_lookup[gap, exception, policy]
            assert all(result[key] == original[key] for key in result), (gap, exception, policy)
            traces.append({"gap": gap, "exception": exception, "policy": policy,
                           "original_summary_exactly_reproduced": True, "state": state})
    (out / "navigation-v0.16-projector-traces.json").write_text(json.dumps({
        "analysis": "postrun deterministic verification traces, no new independent observations",
        "freeze": check, "traces": traces}, indent=2) + "\n")
    validation = {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "freeze": study.verify_freeze(),
                  "ladder_rollouts": 32, "sweep_rollouts": 672, "grid_cells": 96,
                  "all_704_energy_ledgers_exact": True, "all_704_rejected_submission_counts_zero": True,
                  "fee20_preexisting_rows_match_v015": len(old_matches), "fee20_projector_rows_match_ladder": 32,
                  "native_trace_replays_matching_exact_summary": len(traces),
                  "expected_outcomes_matched": sum(r["expected_outcome_matched"] for r in ladder["rows"]),
                  "primary_separating_cells": len(primary), "strict_separating_cells": len(strict),
                  "strict_region_equals_primary": primary == strict,
                  "projector_covered_primary_cells": sum(c["any_projector_goal"] for c in primary),
                  "export_correction": "Initial two rollout CSVs requested missing ticks and contained a blank column. Postrun exporter preserves them under initial_exports and emits elapsed_ticks from unchanged JSON. No source, policy, prediction, outcome, or freeze changes."}
    (ROOT / "validation/v016-deterministic.json").write_text(json.dumps(validation, indent=2) + "\n")
    lines = ["# v0.16 deterministic results", "", "## Scope and integrity", "",
             "The prediction and implementation freeze preceded the first new projector ladder and fee-grid outcome. The frozen SHA256 is `" + check["freeze_sha256"] + "`. All32 projector ladder runs and672 fee-grid runs completed with exact energy ledgers and zero rejected submissions. All80 fee0.20 rows for preexisting policies reproduce their v0.15 outcome, command, cycle, energy and cost metrics. The32 projector fee0.20 rows reproduce the separate ladder outcomes. Fourteen native verification traces reproduce their complete original summaries and are retained separately.", "",
             "## Simple anticipation against the live fixtures", "",
             "Both projectors reach all four v0.15 live fixtures. This establishes that the four live successes do not demonstrate an advantage in goal completion over a public recurrence rule. The projectors include the preexisting observed_resource bootstrap/fallback and fixed-cost learning. Their comparison with reactive policies measures the performance of that complete public anticipatory controller, not projection in isolation.", "",
             "| Fixture | Commit commands / cycles | Look commands / cycles | v0.15 live commands / cycles |", "|---|---:|---:|---:|"]
    live = {(6, False):(27,8), (6,True):(27,8), (8,False):(34,11), (8,True):(34,10)}
    for pair, prior_live in live.items():
        a, b = [ladder_lookup[*pair, name] for name in study.PROJECTORS]
        lines.append(f"| gap{pair[0]} {'exception' if pair[1] else 'regular'} | {a['elapsed_ticks']} / {a['accepted_decisions']} | {b['elapsed_ticks']} / {b['accepted_decisions']} | {prior_live[0]} / {prior_live[1]} |")
    lines += ["", "The commitment rule succeeds at gap9 regular in45 commands and12 cycles. The full-information reference uses39 commands and10 cycles. Thus two extra cycles can be affordable when meal placement and route choice differ; aggregate cycle excess alone is not a sufficient energy-risk measure. At gap9 exception, commit strands and look stops; the reference succeeds in37 commands and10 cycles. The original v0.15 public policies all fail gap9 in both layouts.", "",
              "## The separating region", "", "The primary region has8 of the96 tested gap-fee-layout cells. Either projector covers6/8 (75%): all5 regular cells and1/3 exception cells. The stricter definition requiring failure of observed_resource as well yields the same region. The reference has80 native goal witnesses across the grid. These are finite deterministic counts, not sampled performance estimates.", "",
              "| Decision fee | Regular separating gaps | Exception separating gaps | Projector coverage |", "|---:|---|---|---|"]
    for fee in study.FEES:
        pair = [next(b for b in sweep["boundaries"] if b["fee_subunits"] == fee and b["exception"] == exc) for exc in (False,True)]
        selected = [c for c in primary if c["fee_subunits"] == fee]
        labels = [", ".join(map(str,b["separating_gaps"])) or "none" for b in pair]
        lines.append(f"| {fee/100:.2f} | {labels[0]} | {labels[1]} | {sum(c['any_projector_goal'] for c in selected)} / {len(selected)} |")
    lines += ["", "With free decisions, at least one reactive policy reaches every one of the14 reference-witness worlds. The0.05 fee also produces no separation. Off-route exception depots therefore do not create a fee-free separating region in this ladder family. The exception boundary is not monotone in gap: at fee0.40, gap7 separates and gap8 does not. Batch/meal alignment and the threshold rule explain why a single spacing-to-range ratio is incomplete. Report exact tested cells rather than a smooth frontier.", "",
              "The projectors miss both exception gap9 cells at fees0.10 and0.20. Failure of the full-information reference at gap10 and at gap9 with higher fees is only absence of a witness from that particular planner; it is not a proof of physical impossibility.", "",
              "## Prospective predictions versus observations", "", "28 of32 exact projector outcome predictions match. The four retained errors are:", ""]
    for row in ladder["rows"]:
        if not row["expected_outcome_matched"]:
            lines.append(f"- {row['case_id']} {row['policy']}: expected {row['expected_outcome']}, observed {row['outcome']}.")
    lines += ["", "All five directional sweep predictions are supported within their declared scope: the reference witness boundary matched the hand prediction; both gap8 layouts are covered; positive fees create separation while tight-gap looks can lose feasibility; fee0 has no separation; look weakly exceeds commit on exception goal outcomes at fee0.20 but does not dominate across the full grid. The evidence for fee effects is the discrete table, not a claim of globally monotone growth in region size.", "",
              "Commit’s exception outcomes are especially phase-sensitive: stopped at gaps3,4,5; goal at6; stopped at7; goal at8; stranded at9; stopped at10. A generic claim that blind commitment fails on gap8 would have been wrong. The explanatory inspection of these trajectories is post hoc.", "",
              "## Export-only correction", "", "The frozen exporter initially requested a nonexistent `ticks` summary field, leaving that CSV column blank. Native JSON already contained the correct `elapsed_ticks`. The separate postrun script preserves initial CSVs under `results/v016/initial_exports/` and regenerates them with `elapsed_ticks`. Frozen source, predictions, policies and all outcomes remain unchanged. `validation/v016-deterministic.json` records the correction and verifies the original freeze still matches."]
    (ROOT / "docs/V016_DETERMINISTIC_RESULTS.md").write_text("\n".join(lines) + "\n")
    print(json.dumps(validation, indent=2))


if __name__ == "__main__":
    main()
