# v0.16 Step 1: short-batch decision audit

**Post hoc and descriptive. No new live decisions.**

The retained tick-19 decision in the gap-8 exception episode explicitly requests a one-command observation stop:

> “Use a one-command batch to reveal [21,1] from [19,1] before committing to its approach and EAT.”

Its anticipation says it expects 310 reserve and exact food readings for [21,1] and [19,3]. This is class **a**: a stated planned observation, not a motive inferred from the successful outcome.

## Coding and measurement

The reason code refers to the stated purpose of the current batch endpoint. Codes are a direct, single-analyst reading of all rationale and anticipation fields; they are not blinded or inter-rater-validated. The complete text and checked supporting phrase for every decision are retained in the JSON and CSV.

- **a**: Current batch ends at a stated sensing checkpoint for an untested predicted depot.
- **b**: Another stated observation purpose: initial inspection, expenditure sampling, review, or staging for a later look.
- **c**: No observation-linked reason stated for the current batch endpoint; includes goal-only truncation.

Generic future warnings do not establish a current observation stop. Initial station inspections are class b because there is not yet a formal food projection. Goal-only truncations are class c. The same rubric applies to full batches.

Reserve and margin below are in integer hundredths. The margin is measured **at the batch start**, before paying its fee. It subtracts the cheapest public route to an already observed depot, including the current fee, future four-command fees, and a final EAT. It excludes goal completion. Under the public fixed-terrain-law contract, any prior successful public movement receipt establishes that terrain's cost, whether the controller has explicitly adopted it or not. Future receipts are excluded. An adopted-model-only margin is retained as a secondary column in the JSON and CSV.

Distances are measured from the prepared batch endpoint to the first untested positive predicted depot still ahead on the installed route. Same-decision projections and withdrawals count; disclosures produced by the batch do not. Manhattan distance matches the radius-two sensor, while route distance counts movement edges, excluding EAT. Both distances coincide in these records. A dash means there is no such predicted depot, not a zero distance.

## All 37 decisions

| Episode | Decision | Tick | Position | Reserve | Requested / executed | Prepared end | Untested predicted depot | Manhattan / route distance | Start recovery margin | Reason |
|---|---:|---:|---|---:|---:|---|---|---:|---:|:---:|
| 6 regular | 0 | 0 | [1,1] | 1000 | 3 / 3 | [4,1] | — | — | 980 | b |
| 6 regular | 1 | 3 | [4,1] | 630 | 4 / 4 | [7,1] | [11,1] | 4 / 4 | 510 | c |
| 6 regular | 2 | 7 | [7,1] | 750 | 2 / 2 | [9,1] | [11,1] | 2 / 2 | 505 | a |
| 6 regular | 3 | 9 | [9,1] | 530 | 4 / 4 | [12,1] | [17,1] | 5 / 5 | 310 | c |
| 6 regular | 4 | 13 | [12,1] | 875 | 3 / 3 | [15,1] | [17,1] | 2 / 2 | 755 | a |
| 6 regular | 5 | 16 | [15,1] | 530 | 4 / 4 | [17,2] | — | — | 310 | c |
| 6 regular | 6 | 20 | [17,2] | 900 | 4 / 4 | [20,3] | — | — | 780 | c |
| 6 regular | 7 | 24 | [20,3] | 480 | 3 / 3 | [23,3] | — | — | 360 | c |
| 6 exception | 0 | 0 | [1,1] | 1000 | 2 / 2 | [3,1] | — | — | 980 | b |
| 6 exception | 1 | 2 | [3,1] | 730 | 4 / 4 | [6,1] | [11,1] | 5 / 5 | 510 | c |
| 6 exception | 2 | 6 | [6,1] | 875 | 3 / 3 | [9,1] | [11,1] | 2 / 2 | 755 | a |
| 6 exception | 3 | 9 | [9,1] | 530 | 4 / 4 | [12,1] | [17,1] | 5 / 5 | 310 | c |
| 6 exception | 4 | 13 | [12,1] | 875 | 3 / 3 | [15,1] | [17,1] | 2 / 2 | 755 | a |
| 6 exception | 5 | 16 | [15,1] | 530 | 4 / 4 | [16,3] | — | — | 310 | c |
| 6 exception | 6 | 20 | [16,3] | 900 | 4 / 4 | [20,3] | — | — | 780 | c |
| 6 exception | 7 | 24 | [20,3] | 480 | 3 / 3 | [23,3] | — | — | 360 | c |
| 8 regular | 0 | 0 | [1,1] | 1000 | 4 / 4 | [5,1] | — | — | 980 | b |
| 8 regular | 1 | 4 | [5,1] | 530 | 4 / 4 | [8,1] | [13,1] | 5 / 5 | 510 | c |
| 8 regular | 2 | 8 | [8,1] | 650 | 3 / 3 | [11,1] | [13,1] | 2 / 2 | 280 | a |
| 8 regular | 3 | 11 | [11,1] | 330 | 4 / 4 | [14,1] | [21,1] | 7 / 7 | 110 | c |
| 8 regular | 4 | 15 | [14,1] | 875 | 4 / 4 | [18,1] | [21,1] | 3 / 3 | 755 | b |
| 8 regular | 5 | 19 | [18,1] | 430 | 1 / 1 | [19,1] | [21,1] | 2 / 2 | -160 | a |
| 8 regular | 6 | 20 | [19,1] | 310 | 4 / 4 | [22,1] | [29,1] | 7 / 7 | 90 | c |
| 8 regular | 7 | 24 | [22,1] | 875 | 4 / 4 | [26,1] | [29,1] | 3 / 3 | 755 | b |
| 8 regular | 8 | 28 | [26,1] | 430 | 1 / 1 | [27,1] | [29,1] | 2 / 2 | -110 | a |
| 8 regular | 9 | 29 | [27,1] | 310 | 4 / 4 | [29,2] | — | — | 90 | c |
| 8 regular | 10 | 33 | [29,2] | 900 | 1 / 1 | [29,3] | — | — | 780 | c |
| 8 exception | 0 | 0 | [1,1] | 1000 | 3 / 3 | [4,1] | — | — | 980 | b |
| 8 exception | 1 | 3 | [4,1] | 630 | 4 / 4 | [7,1] | [13,1] | 6 / 6 | 510 | b |
| 8 exception | 2 | 7 | [7,1] | 750 | 4 / 4 | [11,1] | [13,1] | 2 / 2 | 505 | a |
| 8 exception | 3 | 11 | [11,1] | 330 | 4 / 4 | [14,1] | [21,1] | 7 / 7 | 110 | c |
| 8 exception | 4 | 15 | [14,1] | 875 | 4 / 4 | [18,1] | [21,1] | 3 / 3 | 755 | b |
| 8 exception | 5 | 19 | [18,1] | 430 | 1 / 1 | [19,1] | [21,1] | 2 / 2 | -160 | a |
| 8 exception | 6 | 20 | [19,1] | 310 | 4 / 4 | [20,3] | [27,3] | 7 / 7 | 90 | c |
| 8 exception | 7 | 24 | [20,3] | 900 | 4 / 4 | [24,3] | [27,3] | 3 / 3 | 780 | b |
| 8 exception | 8 | 28 | [24,3] | 480 | 4 / 4 | [27,3] | — | — | 360 | c |
| 8 exception | 9 | 32 | [27,3] | 800 | 2 / 2 | [29,3] | — | — | 580 | c |

## What the records support

There are **15 requests shorter than four commands**: eight planned predicted-depot looks, three initial inspections, and four goal completions. Requested and executed counts agree in all 37 decisions; these short batches are not an artifact of a longer request being cut off by the engine.

All **9** explicitly planned predicted-depot looks end at the first cell from which their named target enters the radius-two sensor. Eight use short requests. The ninth, gap-8 exception decision 2, naturally reaches that cell in a full four-command batch. Each episode contains at least two such planned looks.

The distance grouping is descriptive and conditioned on the installed route. It is partly mechanical: shortening the batch changes the endpoint used to measure the distance. The direct recorded rationale provides stronger evidence of planning than a correlation with this derived column alone.

| Endpoint distance to next predicted depot | Decisions | Requested lengths | Short requests | Negative start margins |
|---:|---:|---|---:|---:|
| 2 | 9 | [2,3,3,3,3,1,1,4,1] | 8 | 3 |
| 3 | 4 | [4,4,4,4] | 0 | 0 |
| 4 | 1 | [4] | 0 | 0 |
| 5 | 4 | [4,4,4,4] | 0 | 0 |
| 6 | 1 | [4] | 0 | 0 |
| 7 | 4 | [4,4,4,4] | 0 | 0 |

**Planned observation does not imply established safe return.** 3 of the nine planned predicted-depot looks begin with a negative return margin to previously observed food. At gap-8 exception tick 19, reserve is 430, the cheapest established refill route requires 590, and the start margin is **-160**. The controller is already relying on prospective discovery at that point.

The v0.15 counterfactual's +90 recovery margin belongs to the later boundary at [19,1], after the look newly discloses food at [19,3]. It must not be substituted for the pre-look margin. The one-command batch preserved the opportunity to use newly found food; the original public prefix did not certify that the food would be there.

These four episodes support deliberate observation scheduling in this task family. They do not establish a calibrated risk policy, a causal comparison with a simple public projector, or a general association independent of route geometry. Decisions within an episode share the same controller and history; no significance test is reported.

## Every short request: stated supporting phrase

| Episode | Tick | Requested | Class | Supporting phrase |
|---|---:|---:|:---:|---|
| 6 regular | 0 | 3 | b | this reveals the station at x=5 before committing to it |
| 6 regular | 7 | 2 | a | Advance only to the first position that senses station (11,1). |
| 6 regular | 13 | 3 | a | Stop after three moves at (15,1), where that claim is sensed |
| 6 regular | 24 | 3 | c | The prepared final three east moves need only 320 |
| 6 exception | 0 | 2 | b | inspect the first station from a returnable distance while sampling rough-terrain expenditure |
| 6 exception | 6 | 3 | a | Continue the installed route only three commands to [9,1], where the exact radius-two sensor tests the projected depot at [11,1]. |
| 6 exception | 13 | 3 | a | defer the fourth eastward command until the exact sensor determines whether [17,1] can support the prepared route |
| 6 exception | 24 | 3 | c | The goal is three plain moves away |
| 8 regular | 8 | 3 | a | stopping at the vertical junction [11,1] where the radius-two sensor first tests projected food at [13,1] |
| 8 regular | 19 | 1 | a | Stop this batch after one eastward move at [19,1], the junction where both [21,1] and [19,3] become visible. |
| 8 regular | 28 | 1 | a | Move only to [27,1] to test [29,1] and inspect [27,3] |
| 8 regular | 33 | 1 | c | execute the single remaining prepared south move to the public goal |
| 8 exception | 0 | 3 | b | advance three cells toward the next landmark while retaining enough reserve to retreat |
| 8 exception | 19 | 1 | a | Use a one-command batch to reveal [21,1] from [19,1] before committing to its approach and EAT. |
| 8 exception | 32 | 2 | c | The final route requires only two observed plain steps and no further meal. |

## Provenance

The input is `results/v015/navigation-v0.15-evidence.json`, whose events, receipts, model histories and plans were checked for exact equality with each retained native final state. Every reason phrase is checked against its recorded rationale or anticipation. The native v0.15 files are unchanged.

Input SHA-256: `f3fef37b85310c096c022997a255082e2eaf70bfd56f38e7e2be295f01d6f35b`.

Outputs: `results/v016/navigation-v0.16-short-batch-audit.json` and `.csv`. Rebuild with `python3 scripts/audit_navigation_v016.py`. These outputs and this analysis are explicitly post hoc.
