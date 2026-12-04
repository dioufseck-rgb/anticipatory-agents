# v0.17 Step 6: results of the instruction ablation

All six registered fresh contexts completed and reached the goal. **All six
created explicit positive food projections, and all six requested at least one
short batch ending at the first sensor-entry point for an untested predicted
depot.** The high-level invitation paragraph was therefore not necessary for
these behaviors in these six episodes under the remaining action contract.

This is a descriptive historical comparison. There is one original prompted
v0.15 recording per layout, not a contemporary randomized control group. The
result does not establish equivalence, a general null instruction effect, or
construction without pattern-related guidance.

## Exact intervention and retained guidance

The complete second paragraph of `docs/V015_CONTROLLER.txt`, 68 words, was
removed. It invited construction of food models from experience and anticipation
of expenditure, and also contained geometry, hidden-food, landmark and recurrence
caveats. Only the mechanically necessary CLI module name changed elsewhere.
The captured diff and tests establish this exact deletion.

Capture, projection, withdrawal, conditional planning, projection audits and
their examples remained in the instructions and public packet. An illustrative
projection probability 0.8 remained. The geometry, named station landmarks,
sensor, energy costs, planning engine and unrestricted original stop semantics
were unchanged. Thus this is removal of the introductory invitation within a
still-informative contract, not removal of all analogical scaffolding.

The freeze `0adce6f209174effdea168f548fd434f06deea03559e787532befb8880421b86`
and all copied controller instructions still match. All six native replays and
invariant audits pass; every energy ledger reconciles; there were no rejected
submissions. The cohort contains 66 paid decisions and 204 physical commands.

## All six episodes

| Layout | Context | First projection tick | Projected instances | Short predicted looks | All aligned looks / opportunities | Commands | Paid cycles | Outcome |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Regular | 1 | 0 | 4 | 3 | 3 / 4 | 34 | 11 | Goal |
| Regular | 2 | 0 | 4 | 3 | 3 / 3 | 34 | 12 | Goal |
| Regular | 3 | 3 | 3 | 2 | 3 / 3 | 34 | 11 | Goal |
| Exception | 1 | 2 | 4 | 2 | 2 / 2 | 34 | 11 | Goal |
| Exception | 2 | 0 | 5 | 3 | 3 / 4 | 34 | 11 | Goal |
| Exception | 3 | 4 | 4 | 2 | 2 / 2 | 34 | 10 | Goal |

An instance is an explicit translated patch; a patch may contain more than one
food/absence claim. Withdrawn hypotheses remain counted in the immutable
construction history. An opportunity is the first sensor entry for the next
untested positive predicted depot on the prepared route within four commands.
It is selected before dispatch, including same-cycle model construction.

Across 50 decisions approaching a predicted depot, 18 contained a sensor-entry
opportunity. Sixteen actual endpoints aligned with first entry: 15 requested
short batches and one full-four batch. There were 24 short requests in total;
the remaining short requests are not silently counted as predictive looks.
All six explicitly adopted the rough movement cost of 125 from receipts.

### Historical matched-world comparison

| Prompted v0.15 recording | First projection tick | Short predicted looks | Aligned looks / opportunities | Commands | Paid cycles |
|---|---:|---:|---:|---:|---:|
| Gap 8 regular | 4 | 3 | 3 / 3 | 34 | 11 |
| Gap 8 exception | 3 | 1 | 2 / 2 | 34 | 10 |

Both old recordings projected food and reached the goal. All new episodes also
used 34 physical commands, with paid cycles ranging from 10 to 12. Re-executing
the old retained actions to apply the frozen measures is exact replay, not a
new prompted controller run. The small historical comparison does not support
a causal conclusion that deletion accelerated construction or changed efficiency.

## Post hoc descriptive checks

### Three controllers projected before gathering new experience

Regular contexts 1 and 2 and exception context 2 created their first projections
at tick 0, from the single starting depot and the supplied station landmarks.
Their initial numerical confidences were 0.75, 0.70 and 0.70. Those claims were
formal model construction, but they preceded any repeated food observation.
The other three first projected at ticks 3, 2 and 4, after a second station's
food entered their returned evidence.

This matters for the next research question. Persistence of projection after
the deletion does not establish that the analogy or its confidence was learned
from a sufficiently informative sample. The retained vocabulary and affordances
still make station analogy readily available. The numerical confidence choices
are not validated by these selected worlds.

### Two passed entry points were retained, with their context

Regular context 1 requested four east moves at tick 0 and passed the first
sensor entry for `[5,1]` at `[3,1]`, returning at the station itself. Its stated
reason was that the four-move batch remained affordable even if food were absent.
This was the initial short gap, before the constrained long legs.

Exception context 2 passed the first entry for projected `[27,3]` in a later
four-command batch. At that point actual food `[25,3]` was already observed,
and the controller explicitly replaced its speculative meal with an observed-only
route. It left the old projection active until subsequent evidence refuted it.
The prepared route still passed the predicted cell, so the frozen approach
measure correctly retained it in the denominator; the resource forecast no
longer depended on that food. This pass is not evidence of an unaffordable blind
commitment. Both passes are descriptive measurements, not automatic errors.

### All exception controllers repaired the route

Each exception context observed absence at `[21,1]` and food at `[19,3]`, then
replaced the prepared route before attempting the false station meal. Each
subsequently tried a displaced-depot hypothesis near `[27,3]`. That hypothesis
was false, but actual food `[25,3]` was disclosed in time, and each installed an
observed route through it. There were nine withdrawal requests in total, three
per exception episode. This supports model revision and useful observation
scheduling in the retained traces; it does not establish probability calibration
or episode-level necessity of the later speculative patch.

## Evidence and scope

The complete [aggregate](../results/v017/navigation-v0.17-ablation.json) contains
all public packets, native receipts, requests, histories, actual endpoints,
opportunity denominators, retained model operations, shadows and replay checks.
The [episode table](../results/v017/navigation-v0.17-ablation-episodes.csv) and
[decision table](../results/v017/navigation-v0.17-ablation-decisions.csv) include
every assigned episode and accepted decision. Private truth is kept as a labeled
retrospective display layer and never enters the public look-target selection.

The prospective conclusion is narrow and complete: all six ablated contexts
still projected food and shortened batches before testing predictions under
the remaining contract. The post hoc timing and repair observations explain
what that persistence consisted of and why it does not settle data-driven belief
formation.
