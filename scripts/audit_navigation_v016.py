"""Build the post hoc v0.15 decision audit requested for v0.16 Step 1."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.navigation_v016_audit import REASON_CLASSES, audit_run, summarize


def compact(value):
    return json.dumps(value, separators=(",", ":"))


def build():
    source = ROOT / "results/v015/navigation-v0.15-evidence.json"
    evidence = json.loads(source.read_text())
    rows = []
    for run in evidence["runs"]:
        session = ROOT / run["session"]
        initial = json.loads((session / "private/initial_state.json").read_text())
        final = json.loads((session / "private/state.json").read_text())
        for key, state_key in (("events", "events"), ("observations", "observations"),
                               ("model_history", "map_models"), ("self_model_history", "execution_models"),
                               ("plans", "plans")):
            if run[key] != final[state_key]:
                raise ValueError("Evidence differs from retained native recording: " + key)
        public_rules = {key: initial[key] for key in ("decision_fee", "batch_limit", "sensor_radius", "horizon", "max_cycles")}
        rows.extend(audit_run(run, public_rules))
    if len(rows) != 37:
        raise ValueError("Expected all 37 decisions")
    data = {"study": "navigation-v0.16-step1", "analysis_status": "post_hoc_descriptive",
            "source": {"path": str(source.relative_to(ROOT)), "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                       "all_events_matched_retained_native_states": True},
            "energy_units": "integer hundredths; divide by 100 for ordinary energy units",
            "reason_classes": REASON_CLASSES,
            "definitions": {
                "recovery_margin": "Reserve before the current fee minus the cheapest certified route to a previously observed depot, including a new fee, future four-command fees, and a final EAT. The goal is excluded. Any prior successful public receipt establishes its fixed terrain cost, whether adopted or not. The adopted-model-only margin is secondary.",
                "distance": "Prepared endpoint after requested commands, using same-decision model updates but only pre-execution raw disclosures. First active positive predicted depot at or ahead of that endpoint on the installed route. Manhattan matches sensing; route moves exclude EAT. Null means no such predicted depot, not zero distance.",
                "reason_coding": "Manual direct reading of rationale and anticipation; the current endpoint must be justified. Future hypothetical refutations or intentions alone do not establish a current observation stop. Quoted phrases are validated against the retained text. One analyst, not blinded or inter-rater-validated.",
                "full_batches": "The same reason rubric applies to all decisions; a full batch may itself end at a planned sensing checkpoint.",
            }, "summary": summarize(rows), "decisions": rows}
    out = ROOT / "results/v016"
    out.mkdir(parents=True, exist_ok=True)
    (out / "navigation-v0.16-short-batch-audit.json").write_text(json.dumps(data, indent=2) + "\n")
    columns = ["episode", "decision_index", "tick", "position", "reserve", "requested_commands", "executed_commands",
               "prepared_endpoint", "nearest_untested_predicted_depot", "distance_manhattan", "distance_route_moves",
               "established_recovery_margin_at_start", "owned_model_recovery_margin_at_start", "reason_class", "reason_purpose", "supporting_field", "supporting_phrase",
               "rationale", "anticipation"]
    with (out / "navigation-v0.16-short-batch-audit.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: compact(row[key]) if isinstance(row[key], (list, dict)) else row[key] for key in columns})
    def cell(value):
        return "—" if value is None else compact(value) if isinstance(value, list) else str(value)
    lines = ["# v0.16 Step 1: short-batch decision audit", "", "**Post hoc and descriptive. No new live decisions.**", "",
        "The retained tick-19 decision in the gap-8 exception episode explicitly requests a one-command observation stop:", "",
        '> “Use a one-command batch to reveal [21,1] from [19,1] before committing to its approach and EAT.”', "",
        "Its anticipation says it expects 310 reserve and exact food readings for [21,1] and [19,3]. This is class **a**: a stated planned observation, not a motive inferred from the successful outcome.", "",
        "## Coding and measurement", "",
        "The reason code refers to the stated purpose of the current batch endpoint. Codes are a direct, single-analyst reading of all rationale and anticipation fields; they are not blinded or inter-rater-validated. The complete text and checked supporting phrase for every decision are retained in the JSON and CSV.", ""]
    lines += [f"- **{key}**: {meaning}" for key, meaning in REASON_CLASSES.items()]
    lines += ["", "Generic future warnings do not establish a current observation stop. Initial station inspections are class b because there is not yet a formal food projection. Goal-only truncations are class c. The same rubric applies to full batches.", "",
        "Reserve and margin below are in integer hundredths. The margin is measured **at the batch start**, before paying its fee. It subtracts the cheapest public route to an already observed depot, including the current fee, future four-command fees, and a final EAT. It excludes goal completion. Under the public fixed-terrain-law contract, any prior successful public movement receipt establishes that terrain's cost, whether the controller has explicitly adopted it or not. Future receipts are excluded. An adopted-model-only margin is retained as a secondary column in the JSON and CSV.", "",
        "Distances are measured from the prepared batch endpoint to the first untested positive predicted depot still ahead on the installed route. Same-decision projections and withdrawals count; disclosures produced by the batch do not. Manhattan distance matches the radius-two sensor, while route distance counts movement edges, excluding EAT. Both distances coincide in these records. A dash means there is no such predicted depot, not a zero distance.", "",
        "## All 37 decisions", "",
        "| Episode | Decision | Tick | Position | Reserve | Requested / executed | Prepared end | Untested predicted depot | Manhattan / route distance | Start recovery margin | Reason |",
        "|---|---:|---:|---|---:|---:|---|---|---:|---:|:---:|"]
    labels = {"gap6_regular": "6 regular", "gap6_exception": "6 exception", "gap8_regular": "8 regular", "gap8_exception": "8 exception"}
    for r in rows:
        distances = "—" if r["distance_manhattan"] is None else f'{r["distance_manhattan"]} / {r["distance_route_moves"]}'
        lines.append(f'| {labels[r["episode"]]} | {r["decision_index"]} | {r["tick"]} | {cell(r["position"])} | {r["reserve"]} | {r["requested_commands"]} / {r["executed_commands"]} | {cell(r["prepared_endpoint"])} | {cell(r["nearest_untested_predicted_depot"])} | {distances} | {cell(r["established_recovery_margin_at_start"])} | {r["reason_class"]} |')
    summary = data["summary"]
    lines += ["", "## What the records support", "",
        f'There are **{summary["short_requests"]} requests shorter than four commands**: eight planned predicted-depot looks, three initial inspections, and four goal completions. Requested and executed counts agree in all 37 decisions; these short batches are not an artifact of a longer request being cut off by the engine.', "",
        f'All **{summary["planned_prediction_looks"]}** explicitly planned predicted-depot looks end at the first cell from which their named target enters the radius-two sensor. Eight use short requests. The ninth, gap-8 exception decision 2, naturally reaches that cell in a full four-command batch. Each episode contains at least two such planned looks.', "",
        "The distance grouping is descriptive and conditioned on the installed route. It is partly mechanical: shortening the batch changes the endpoint used to measure the distance. The direct recorded rationale provides stronger evidence of planning than a correlation with this derived column alone.", "",
        "| Endpoint distance to next predicted depot | Decisions | Requested lengths | Short requests | Negative start margins |",
        "|---:|---:|---|---:|---:|"]
    for group in summary["distance_groups"]:
        lines.append(f'| {group["distance_manhattan"]} | {group["decisions"]} | {compact(group["requested_lengths"])} | {group["short_requests"]} | {group["negative_start_margins"]} |')
    critical = next(r for r in rows if r["episode"] == "gap8_exception" and r["tick"] == 19)
    lines += ["",
        f'**Planned observation does not imply established safe return.** {summary["planned_looks_with_negative_start_margin"]} of the nine planned predicted-depot looks begin with a negative return margin to previously observed food. At gap-8 exception tick 19, reserve is {critical["reserve"]}, the cheapest established refill route requires {critical["established_recovery"]["required_energy"]}, and the start margin is **{critical["established_recovery_margin_at_start"]}**. The controller is already relying on prospective discovery at that point.', "",
        "The v0.15 counterfactual's +90 recovery margin belongs to the later boundary at [19,1], after the look newly discloses food at [19,3]. It must not be substituted for the pre-look margin. The one-command batch preserved the opportunity to use newly found food; the original public prefix did not certify that the food would be there.", "",
        "These four episodes support deliberate observation scheduling in this task family. They do not establish a calibrated risk policy, a causal comparison with a simple public projector, or a general association independent of route geometry. Decisions within an episode share the same controller and history; no significance test is reported.", "",
        "## Every short request: stated supporting phrase", "",
        "| Episode | Tick | Requested | Class | Supporting phrase |", "|---|---:|---:|:---:|---|"]
    for r in rows:
        if r["short_request"]:
            lines.append(f'| {labels[r["episode"]]} | {r["tick"]} | {r["requested_commands"]} | {r["reason_class"]} | {r["supporting_phrase"]} |')
    lines += ["", "## Provenance", "",
        "The input is `results/v015/navigation-v0.15-evidence.json`, whose events, receipts, model histories and plans were checked for exact equality with each retained native final state. Every reason phrase is checked against its recorded rationale or anticipation. The native v0.15 files are unchanged.", "",
        f'Input SHA-256: `{data["source"]["sha256"]}`.', "",
        "Outputs: `results/v016/navigation-v0.16-short-batch-audit.json` and `.csv`. Rebuild with `python3 scripts/audit_navigation_v016.py`. These outputs and this analysis are explicitly post hoc.", ""]
    (ROOT / "docs/V016_SHORT_BATCH_AUDIT.md").write_text("\n".join(lines))
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
