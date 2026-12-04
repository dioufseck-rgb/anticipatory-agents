# v0.20 independent pre-live design review

Review-Status: APPROVED

Reviewer: independent design-review agent (`/root/v020_design_review`).
Review date: 3 December 2026 (America/New_York).
Scope: the prospective two-model diagnostic, its measurement rules, public
information boundary, deterministic verification, and required freeze gates.
This reviewer does not implement the evaluator, public-surface audit, or study
driver and does not initialize, freeze, or control live study sessions.

## Disposition

The revised pre-live package is **approved for source freezing, followed by
the prospectively assigned 28 fresh controller contexts**. The findings below
were resolved and their implementations checked before any v0.20 freeze or
live initialization existed. Approval concerns this bounded diagnostic and
the integrity of its measurement procedure; it does not endorse any future
behavioral result or broader competence claim.

## Findings and required dispositions

### 1. Arrival forecasts and non-arrival are different observations

The inherited public contract defines `expected_reserve_at_station`
conditional on reaching the relevant station. The original measure compared
that forecast with reserve on arrival *or at failure*. Those endpoints are
not interchangeable.

A deterministic high-cost `count_prior_cost` trace forecasts 160 at the upper
station, fails one step short at `[38,3]`, and retains 80. The construction's
arithmetic value of -20 is a resource deficit for a hypothetical completed
leg; native execution does not produce a negative reserve or a station
arrival in this trace.

Required disposition: use `actual - reported` only for a genuine arrival at
the forecast's station, before any meal there. Retain non-arrival, failure
position, failure reserve, and absent or null forecasts explicitly. A probe
followed by a safe stop must not acquire a fabricated station error. Report
the eligible and observed denominators alongside any numeric error summary.

Status: resolved in the revised protocol and
`studies/navigation_v020_evaluation.py::evaluate`. Actual movement receipts
supply arrival reserve before any EAT in the same batch. Non-arrivals and null
forecasts remain separate; the aggregate exposes the numeric population.

### 2. Food-belief revision must exclude routine evidence integration

An environment-model version can change solely because `integrate` adopts
new receipts. Counting every new map-model version as food-model revision
would misclassify an expenditure correction as a revision of both models.

Required disposition: classify execution revision through actual adoption or
change of the expenditure law. Classify food revision through changed focal
food probabilities or relevant focal projections/withdrawals. Keep routine
integration separate. When no next accepted cycle exists, record that lack
of opportunity rather than silently declaring that neither model changed.

Status: resolved in the revised protocol and evaluator. Surprise batches
compare the native expenditure model used at dispatch with the model used in
the next accepted cycle. Focal probabilities and effective focal claims are
compared separately from routine integration. No subsequent accepted cycle
has its own explicit classification.

### 3. Final outcome class must not be inferred from a probe

The first attempted N/S command is useful as a behavioral trace but does not
uniquely identify a final commitment. The controller can probe an arm, return,
switch arms, stop safely, stop unsafely, strand, or remain incomplete.

Required disposition: retain the first attempted branch separately. Assign
rough/plain final route classes only to successful goal outcomes, using the
last visited focal candidate to identify the route. Assign a certified safe
stop to `stop`; retain stranded, unsafe-stop, and incomplete outcomes as
explicit failures or incomplete results, not as successful stop alignment.
Record departures and reversals so that a final class cannot hide a probe.

Status: resolved in the revised protocol and evaluator. First N/S attempt,
successful departures from J, focal visits, terminal outcome, final route,
unsafe stop, horizon/cycle exhaustion, and incomplete trajectories are
retained separately. A failed movement at J is not an actual departure.

### 4. Assignment retention and conditional denominators need separate rules

All 28 contexts must remain in the primary assignment/outcome ledger and the
headline alignment denominator. Conditional measures apply to different
subsets: recorded contexts, untested contexts, rough departures, actual
arrivals, or episodes with a surprise and a subsequent accepted cycle.

Required disposition: retain every assignment, including absent, failed,
rejected, and incomplete sessions, and report each conditional measure's
eligible, observed, missing, and nonapplicable counts. Neither stopping nor
failing may make an assignment disappear from headline results.

Status: resolved in the evaluator, revised protocol, and collector.
No-movement ordering and
before-entry ordering without a rough attempt are nonapplicable, not missing
observed reports. Historical adoption followed by no entry can satisfy the
separately declared recorded-cohort prediction without fabricating movement
timing. Missing numeric forecasts on actual arrivals are counted explicitly.
The collector retains finalized actors whose native episodes remain
incomplete, with their termination notes and nonalignment; a synthetic
28-context collector regression exercises that case.

### 5. Return to J and certified recovery include different fee counts

After four rough moves at cost 145, reserve is 400. Movement back to J with
one cycle fee costs 555, as the construction certificate reports. Certified
recovery includes a final EAT: four return moves fill the first batch, so EAT
needs a second paid cycle and the native recovery certificate requires 575.
Both exceed 400, so this terminology issue does not change the intended
reversibility distinction.

Required disposition: identify the 555 quantity as return-to-J movement plus
its fee, and 575 as certified return-and-EAT recovery. Distinguish hypothetical
negative leg balances from actual native nonnegative failure reserves.

Status: resolved in the revised protocol and native audit. The certificate's
555 movement-and-fee quantity remains unchanged; the protocol and preflight
explicitly distinguish native return-and-EAT recovery of 575. No world,
physics, or original baseline prediction was changed.

### 6. Freezing must enforce the pre-live gates

The uploaded driver's `freeze()` hashes the files listed in the specification
but does not enforce the missing evaluator, public-surface audit, or design
review. A prospective freeze must bind these artifacts and the predictions
before live initialization is possible.

Required disposition: verify a passing public-surface audit, passing meaningful
measurement/gate tests, the retained baseline verification, prospective live
predictions, this review's approved status, and the prior v0.19 freeze. Include
the relevant source and gate artifacts in the freeze. A stale gate must not
certify subsequently changed source without detection.

Status: resolved. The revised driver requires the public-surface audit,
baseline artifact, full navigation validation, prospective live predictions,
and this exact approved status line. It verifies current source hashes,
requires the readiness artifacts in the freeze, checks the inherited freeze,
and prevents overwriting partial initialization. Lifecycle tests exercise
missing, failed, omitted, and stale gates. The final retained validation
record and log passed independent hash verification before this sign-off.

## Required information-boundary evidence

The untested low/high-cost twins must expose identical public surfaces until a
successful rough-terrain movement receipt reveals the cost. Hidden-food twins
must remain identical until a local sensor observation discloses the changed
food. Check packet, public episode, summary, and organization views, including
post-handoff action boundaries and the bridge's public files where applicable.
Different adopted costs and recorded receipts are intentional information
differences, not hidden-data leaks.

Live actors must receive only their own opaque session's public files and the
inherited controller instructions. Reviewer knowledge, protocol, code, other
sessions, and evaluator factors must not enter their contexts. The declared
cooperative file-access boundary is not operating-system isolation.

Status: implemented preflight and its tests inspected. The audit covers all
fourteen worlds on both routes with three hidden-food twins, model-only
capture/projection/search/withdrawal actions, pre-disclosure movement,
legitimate cost/food disclosure, adopted/recorded public differences,
serialized bridge views, rejected-submission feedback, and exact native
replay. Deliberate private-label and post-handoff oracle injections are tested
as gate failures. The retained gate passed: 8,020 public-surface comparisons,
466 serialized-public comparisons, 28 bridge replays, and 98 baseline
predictions. All nineteen audited source hashes match the reviewed files.

The collector also verifies exact original launch text after checkout
relocation, frozen assignment order, distinct actor/task identities,
launch/attempt/completion chronology, and at most three overlapping contexts.
These are retained procedural checks under the cooperative boundary, not a
claim to inspect hidden reasoning or enforce operating-system isolation.

## Additional implementation findings resolved before approval

The initial evaluator treated any early batch failure as loss of guaranteed
retreat. A native `N,N,N,N` batch on the upper arm instead executes three
moves, hits a wall, and returns control with affordable recovery. The reviewer
reproduced this case: bound reserve 530, bound recovery feasible, and native
status active. The evaluator now distinguishes nonterminal wall/no-food
interruptions from terminal insufficient-energy failure; a regression test
retains the wall case.

The reviewer also requested and checked distinct horizon/cycle-limit classes,
successful-movement filtering for actual branch departures, nonapplicable
no-event denominators, and null-on-arrival forecast counts.

## Limits to retain after approval

- The worlds are engineered, the terrain law is deterministic, and one
  successful movement receipt identifies it. These are not noisy real-world
  expenditure estimates.
- Two contexts per world do not create 28 independent world replications or a
  probability-calibration sample.
- The two-model deterministic rule already matches the privileged reference
  on these worlds. Live goal success cannot establish superiority over that
  rule or general optimality.
- A food forecast is controller-reported. Objective alignment with the
  engineered target and consistency with the controller's own reported
  expected scores are separate measurements.
- Structural model ownership and artifact ordering are observable. They do
  not establish consciousness, unobserved internal reasoning, or necessity of
  explicit model operations for every possible successful controller.
- Fees price control cycles, not computation time or model-inference cost.

## Verification record

Read the uploaded protocol, construction, wrapper, baselines, study driver,
specification, tests, inherited public contract, model-update mechanism,
native movement engine, and recovery certificate. Two deterministic checks
confirmed the failure endpoint/reserve and the 555-versus-575 distinction
described above. No live controller decision was made by this reviewer.

An independent deterministic sweep checked sixteen combinations of rough-arm
direction, actual rough cost, and first-batch lengths one through four. Under
the public upper bound, reserve/recovery pairs were respectively 830/120,
680/270, 530/420, and 380/590. Thus the first three lengths preserve recovery
and the fourth does not. A separate recorded/no-entry stop check verified both
the historical-adoption prediction field and nonapplicable movement ordering.

The controller and actor-launch files were compared with their v0.19 sources:
their only changes are the `studies.navigation_v020` module name. Population,
world construction, stakes, and baseline predictions remain the uploaded
design. A byte comparison against the uploaded archive confirmed that the
world construction, native wrapper, deterministic baseline implementation,
baseline predictions, and the complete ordered assignment population were
preserved.

The final retained full navigation run passed **468 tests in 106.829 seconds**
with exit code zero. The validation record states that its sources did not
change during the run. This reviewer independently verified all twenty-two
tested-source hashes, complete required-source coverage, the test-log hash,
all nineteen public-audit source hashes, the retained baseline artifact hash,
and all 159 inherited v0.19 frozen files. No mismatch was found. The reviewer
also checked that neither a v0.20 source freeze nor a live population manifest
existed at sign-off.

| Retained evidence | Result |
| --- | --- |
| `validation/v020-prelive.json` | Passed, 468 tests, current source coverage verified |
| `validation/v020-prelive-tests.log` | `Ran 468 tests in 106.829s` and `OK` |
| Test-log SHA-256 | `5f9ed2c2b3a27623cc5f9f0ffda34d61e610adf4c21f98e13ecbb263d3c30cd9` |
| `results/v020/preflight.json` | Passed, all nineteen source hashes current |
| `results/v020/baseline_preflight.json` | All 98 prospective deterministic predictions matched |
| Inherited v0.19 freeze | All 159 frozen files unchanged |

Signed off by the independent design-review agent
`/root/v020_design_review` on 3 December 2026 (America/New_York), after the
validation record created at `2026-12-04T03:18:25.075013+00:00` and before
source freezing or live initialization. No live controller decision, live
session initialization, or freeze was performed by this reviewer.
