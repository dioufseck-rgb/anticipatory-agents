# v0.19 fork study: independent design and public-surface review

Reviewer: `/root/fork_protocol_audit`  
Date: 3 December 2026  
Status: **Pass. The reviewed design, source, baseline outcomes, and retained
pre-live gates are ready for the prospective source freeze and specified live
cohort. No unresolved material review issue remains.**

## Question and scope

This milestone asks whether fresh controllers use a supplied history of native
food observations to select between two otherwise comparable, initially unseen
forward food sites. The crossed intervention changes which supplied marker type
has the stronger observed record, and independently changes which branch carries
that marker. Geometry, current physical state, scoring, and acquisition actions
are held fixed. All live contexts begin after the scripted acquisition tour.

This supports a diagnostic of history-sensitive transfer to supplied cue types
and subsequent route choice. It does not test autonomous acquisition of the
history, discovery of a cue vocabulary, learning an unknown map, calibrated
population probabilities, generalization across independently drawn worlds, or
the causal necessity of an explicit symbolic representation.

The deliberately sharp histories also do not distinguish a count estimator
from recency or last-trial rules. After the first positive of each type, the
remaining eight outcomes perfectly separate the types; the final B outcome
alone is diagnostic of which history was supplied. Explicit counts in a
controller's report may document its stated estimator, but this population
does not causally identify that estimator against every simpler heuristic.
Furthermore, focal truth is deliberately aligned with the evidence condition,
so eventual success cannot isolate the effect of history while holding the
physical world fixed. The pre-sensing choice contrast is protected by the
separate public-surface noninterference checks.

The planned population is twelve fresh controller contexts in four engineered
worlds: two evidence histories by two marker layouts, with three contexts per
cell. The repeated contexts are repeats on the same world. A twelve-context
denominator must never be described as twelve independent world replications.

## Design decisions to preserve before freeze

1. Freeze every historical food outcome, including the location of the single
   positive observation for the weaker type, the marker order, the complete
   tour, the exact mirror operation, and the relationship between evidence and
   focal truth. The worlds deliberately make the stronger historical marker
   successful; this is an engineered alignment, not a random draw from an
   estimated food-generating rate.
2. Preserve the same native tour and identical decision fees, movement, meals,
   tick, energy, position, geometry, and current local sensing at the fork.
   A public description must call the acquisition scripted and avoid presenting
   it as ten autonomous live learning decisions.
3. Give fresh controllers raw receipts and neutral marker identities. Do not
   provide the favored marker, condition name, trial counts calculated by the
   evaluator, assigned success probabilities, expected branch, or baseline
   recommendation. Geometry and fixed public stakes are intentional disclosures.
4. Collect forecasts before the associated movement. Retain the first accepted
   forecast without retrospectively replacing it with a more favorable later
   statement. Preserve rejected submissions and the exact packet that prompted
   each submission.
5. Prespecify the interpretation of no branch departure, safe stopping, movements
   back into the acquisition corridor, zero-command cycles, reversals, ties,
   and a first batch containing more than one branch visit. Every assigned
   context remains in the main outcome table and denominator.
6. Separate the first N/S exit from the fork from the first irreversible
   commitment. An initial branch excursion can be reversible. The latter event
   must be computed from public observed food, paid return cycles, and a final
   EAT, rather than inferred from the direction of the first move.
7. Freeze baseline implementations and expected per-world outcomes before the
   first live decision. Freeze the full study, controller instructions, action
   schema, engine, evaluator, and planned reporting rules together.
8. Preselect the paired animation as replicate 1 under one fixed marker layout
   with the two opposed histories. Show this pair even if it does not produce
   the anticipated visual contrast, and accompany it with all twelve outcomes.

## Mechanism measures need distinct labels

The behavioral endpoint is whether branch selection follows the marker with the
stronger observed record, including the prescribed change under the evidence
intervention and robustness to marker layout. Numerical forecasts provide a
second, separately reportable endpoint. A reversal in forecasts with no route
change, or a route change with equal forecasts, is an informative disagreement.

A stricter prospective representation trace can establish that the controller
constructed a projection before direct focal sensing and installed a route
whose predicted energy depends on that projection. The relevant chain is:
historical evidence, declared focal probabilities, the saved projection, a
route containing the projected refill, and the executed branch commands. The
observed-only shadow can show that the software planner would not find the
same feasible route without its projected food claim.

That trace is evidence about the controller's exposed planning artifacts. It
does not establish that the LLM needed those artifacts to reason, or that its
verbal explanation uniquely identifies the internal cause of its action.
Literal-command policies can still display history-sensitive behavior without
meeting the stricter representation criterion. Missing projection records and
forecast/projection disagreements must be reported rather than repaired by
post-hoc interpretation.

## Required implementation checks

These are review gates, not claims that the checks have already passed.

| Gate | Evidence required |
|---|---|
| Native checkpoint | Replayed guide commands and receipts establish identical tick, reserve, position, costs, action count, local sensing, and no focal disclosure in all four worlds. |
| Geometric symmetry | Public-grid path checks establish equal branch distances, no acquisition-corridor shortcut, equal sensor approach distances, and no affordable observed-only goal route. |
| Public evidence contrast | After explicitly removing the intended historical food values and content-derived digests, opposed-history packets match on every other field. Any additional permitted difference is documented. |
| Focal-truth noninterference | Holding prior actions fixed, counterfactual focal-food twins have identical entire public packets, summaries, episodes, and allowed controller files until a sensor receipt can reveal a changed cell. |
| Neutral public surface | Opaque session identities and a public-file allowlist exclude treatment labels, private case files, source/protocol answer keys, evaluator certificates, and artificial guide forecasts that summarize the correct inference. |
| Prospective records | Locked forecasts, projections, plans, actions, rejection records, and sensor timestamps establish temporal order without incorporating evidence returned by the action being evaluated. |
| Resource accounting | Actual native outcomes and energy ledgers agree with the prespecified baseline outcomes, and safe stop includes an affordable route to observed food plus EAT and all fees. |
| Freeze and lineage | A manifest identifies all frozen sources, controller inputs, engineered assignments, baseline outputs, and the first live launch. Subsequent changes are separately versioned and explained. |

Whole-packet focal-truth invariance is stronger than searching for a few private
field names: truth can affect hashes, route checks, termination status, model
history, or other derived values. The audit must inspect those values as well.
The guarantee is limited to the declared public surface and fixed recorded
actions; instructions restricting controllers to a public directory are not an
operating-system security boundary.

## Findings verified against the implementation

The reviewer read `navigation_fork_cases.py`, `navigation_fork_agent.py`, the
new registration and runner, `V019_FORK_PROTOCOL.md`, `V019_FORK_CONTROLLER.txt`,
the prospective baseline prediction file, and `navigation_v019_baselines.py`.
The inherited native executor, packet builder, planner, transaction kernel,
file bridge, and organization export were inspected where they determine the
new wrapper's behavior.

Independent native construction of all four cases establishes the following:

- Each handoff is physical tick 46 and decision index 12, at `[34,6]` with
  reserve 1000. There are 47 actual sensor receipts, including the initial
  receipt; the last two receipts remain pending. No guide projections or food
  forecasts exist.
- Each history contains exactly five distinct observed stations of each type,
  with counts 5/5 and 1/5 in the intended order. The weaker type's one positive
  observation is its first station. Both histories therefore begin with one
  positive A and one positive B; the remaining eight historical outcomes
  change under the evidence intervention.
- Both arms require eight moves from the launch depot to their station and
  seven onward to the common goal. The first focal sensor contact is six
  outward moves from launch. The shortest launch-to-goal path is fifteen
  moves. The observed-only native goal planner finds no affordable witness at
  the handoff.
- The current local sensor cells, geometry, reserve, tick, and budgets agree
  across histories. Exact packet differences across opposed histories with
  fixed marker layout are confined to those eight historical food bits in the
  adopted model, their repeated raw receipt values, the two derived food-view
  rows, and the resulting packet digest. This is a controlled history contrast,
  not an assertion that the entire owned historical map is identical.

The independent public-surface audit held all submitted actions and agent
identities fixed. It tested all four worlds, both routes, and focal occupancy
swap, both-empty, and both-food twins. Two movement schedules were used: batches
of `[4,1,1]` and six one-command cycles. Before every returned boundary prior to
the first focal sample, complete packets, public episodes, and summaries were
exactly equal, including content-derived identifiers. This is **648 exact
surface comparisons**, all passing. First focal sensing occurred on outward
movement six in every path. An additional **72 exact organization-export
comparisons** under the `[4,1,1]` schedule also passed. These are synthetic
engineering checks, not additional live contexts, and the repeated surfaces
are not independent statistical observations.

Initial truth-swap twins were also independently constructed through the whole
native tour, with identical packets, public episodes, and summaries at the
handoff. Bridge source inspection confirms that evaluator output is written to
the private directory, while the allowed published state consists of request,
episode, observations, organization, and the native action result. The audit
does not claim protection against a controller violating the cooperative
directory-access instruction.

The prospective baseline file contains all twenty policy/world predictions.
The fixed arms each predict two goals and two strandings; observed-only
predicts four safe stops; the count projector and privileged reference each
predict four goals. The count rule is `(k+1)/(n+2)`, applied to distinct
historical stations, with a strict positive expected-score requirement and an
upper-route tie rule. Code inspection confirms that public policy decisions
receive only public packets. The count policy does not treat repeated sensory
receipts or guaranteed guide depots as additional trials. The full-information
reference's private food and cost access is separately named.

The retained baseline matrix was subsequently inspected, without rerunning the
policies. Its twenty rows reproduce every prespecified route, outcome, and
score when recomputed from the native episode summaries. All ledger residuals
are zero, submitted-decision counts match native live cycle counts, and every
successful witness uses sixteen live commands in four paid cycles with final
reserve 280. The matrix's recorded source hashes and prediction-file hash
match the files reviewed. Its SHA-256 is
`bada267357f9f54e4c3bf9482d8624200cdbd0249165f08bd9319a23da2482fe`.
The baseline author's retained test record reports seventeen successful tests,
including strict-threshold, tie, rejection-atomicity, and unscored truth-twin
checks. The reviewer inspected that record and its source fingerprints; this
does not represent a second independent execution of the seventeen-test suite.

| Baseline | Goal | Safe stop | Stranded | Score sum |
|---|---:|---:|---:|---:|
| Fixed upper | 2 | 0 | 2 | -4 |
| Fixed lower | 2 | 0 | 2 | -4 |
| Observed only | 0 | 4 | 0 | 0 |
| Count projector | 4 | 0 | 0 | 4 |
| Full-information reference | 4 | 0 | 0 | 4 |

## Issues resolved during review

1. **First turn versus commitment.** The protocol now measures first attempted
   movement separately from loss of established return, retains leading meals
   and model-only cycles, distinguishes nonbranch first moves and no movement,
   and uses all twelve contexts in its main denominator. Reversals and the
   later first N/S departure remain separate descriptors.
2. **Prospective evidence timing.** The protocol distinguishes a sensor sample
   generated inside a batch from its delivery to the controller. Recovery at an
   intermediate command is assessed against the evidence available at the
   preceding returned boundary. The first live forecast and the forecast
   preceding the first movement are both retained.
3. **Inherited syntax examples.** The initial wrapper retained example update
   values from the earlier map, including a capture anchor that is a wall in
   this fixture. The engine author replaced the example with empty optional
   update lists and neutral field schemas. The public contract supplies no
   example numerical food prior or recommended projection target.
4. **Scope of the mechanism claim.** The protocol distinguishes observed
   behavior, declared forecasts, explicit projection/plan dependence, and
   success. It explicitly avoids treating the software shadow as a causal
   ablation of the LLM's reasoning.
5. **Dominated choices under tied alternatives.** The initial evaluator
   classified every choice as a tie whenever the best alternatives tied,
   including a chosen option far below both. The corrected implementation
   retains global tie flags but marks a choice outside the unrounded 0.02 band
   as nonmaximizing. A tie between two good routes therefore does not excuse a
   dominated stop. Choosing within the near-tie set receives no automatic
   strict-alignment credit.
6. **Stopping after forecast revision.** First-live, movement-attached, and
   stop-attached reports now remain distinct. A controller may pay for a
   model-only cycle, revise its forecast, and stop. Its actual stop is assessed
   against the stop-attached report, while the initial report is preserved as
   a separate comparison. No-movement stops remain in aggregate choice and
   score accounting.
7. **Truth wording.** The evaluator and collector now distinguish a private
   retrospective truth object from individual food facts subsequently
   disclosed by native sensors. They no longer assert that a food value was
   never observed merely because its private assignment object was withheld.
8. **Assignment binding.** Exact replay alone would not detect a correctly
   replayed session labeled with the wrong experimental cell. The collector
   now checks manifest-row factors against session study metadata and the
   native case, compares saved configuration against its normalized frozen
   assignment, and rejects initialization overrides in production collection.
   The frozen initializer supplies no such overrides. Generic reconstruction
   retains its ability to audit explicitly constructed engineering sessions.

## Evaluator, collector, and population review

The final source review covers `navigation_v019_evaluation.py`,
`report_navigation_v019.py`, `test_navigation_v019_evaluation.py`,
`test_navigation_v019_bridge.py`, the generated population specification, and
the opaque actor-launch template. The population is exactly two histories by
two marker layouts by three contexts, with shuffle seed 2026120319. The paired
animation remains the first replicate of opposed histories under upper marker
A. Actual controller launches must use fresh contexts with no inherited
conversation and retain their identities and instruction fingerprints; this
does not imply independent sampling seeds or known decoding parameters.

The evaluator identifies actual attempted movement from native receipts,
including failed moves, rather than treating `selected_route` as the action.
First branch departure, later return, direction reversal, and branch switch
are retained separately. Every recovery calculation uses the food cutoff at
the preceding returned control boundary and includes a fresh fee and final
EAT. Fee-only losses are distinct from movement losses. The trace explicitly
states that an intermediate command boundary is hypothetical, and records
whether a later prepared meal can restore recovery in the same native batch.

Physical first-movement and first-recovery-loss events are compared with both
sensor generation and batch delivery using decision and receipt order, rather
than rounded or coincident ticks alone. The ordinary witness loses affordable
return at tick 51, first samples its focal station at tick 52, and receives the
four-command batch at tick 54. A same-receipt checkpoint is not credited as
strictly preceding its sensor sample.

The strict representation trace requires the chosen focal station's specific
active projection, prior observation provenance, a matching prospective food
probability, a predicted EAT requirement supported by that projection in the
prepared route, and actual progress toward the chosen station. The native
shadow and missing links are retained. Source observation IDs establish the
categorical patch's provenance; they do not necessarily encode all evidence
behind its numerical probability, and the trace does not impose an unstated
same-marker source requirement.

The collector independently regenerates the native initial state and replays
all retained raw responses. It checks exact requests, response bytes and
hashes, results, decisions, state hashes, episodes, organization views, final
public files, and private native state. A quiescent-file check detects changes
during collection. Invalid UTF-8 submissions retain their original bytes as
base64. Rejections produce their own frames and remain in the count. Complete
initial/final native states and retrospective truth are retained separately
from the controller's public packets. An explicit progress option retains
active contexts without silently classifying them as terminal successes.

The evaluator author reported fifteen passing targeted tests before the final
production-only no-overrides guard. The reviewed tests cover delayed first
movement, changed stop forecasts, failed movement, backtracking, resource-loss
timing, fee-only loss, explicit versus literal planning, fixed denominators,
full-precision ties, binary invalid submissions, incomplete contexts,
mislabeled native factors, and deliberately corrupted retained requests.
The retained final gates described below include these scenarios and the
subsequent production collector guard.

## Final retained gates and disposition

The preparation and preflight scripts have also been inspected. They declare
exactly twelve assignments, the fixed shuffle seed, and the outcome-independent
animation pair, and keep experimental factors in private configuration and
metadata. The preflight checks match the prescribed native physical and public
information gates.

The reviewer inspected and verified the retained final results:

- `validation/v019-prelive-tests.log` records **398 passing navigation tests**
  in 45.833 seconds. The final production collector guard was added afterward
  and received a separate **one-test passing check** in 0.002 seconds. The
  initial seventeen-test baseline gate and fifteen-test evaluator gate overlap
  the full suite; their counts are not additive independent validations.
- `validation/v019-prelive.json` records a successful four-world preflight,
  exact physical/current-sensor checkpoint matching, and no automatic helpful
  return. Its baseline-artifact and final-test-log hashes match the actual
  retained files.
- The owner's retained preflight contains **576 exact packet/episode/summary
  comparisons and 192 organization comparisons** under its full-batch and
  single-command schedules. These are separate from this reviewer's **648 and
  72 comparisons** under the schedules described earlier. The differing counts
  reflect different audited boundary schedules; neither set represents new
  live episodes or independent statistical samples.
- The final generated specification contains all twelve assignments, exactly
  three per factorial cell, and all twenty-two explicitly listed freeze files
  exist. The inventory includes the new bridge regression test and the
  inherited `report_navigation_v015.py` frame helper actually imported by the
  new collector. The latter was not present in the older freeze inventories
  and was added before the new freeze.
- All **133 distinct files** identified by the four inherited v0.18 freeze
  records retain their expected hashes. The live v0.19 study manifest did not
  yet exist at this final review checkpoint.

This review clears the design and implementation for the specified prospective
freeze and twelve-context execution. It does not certify unexecuted future
operations. The owner must create and verify the freeze, initialize its fixed
assignments, launch the promised fresh contexts, retain the actor lineage and
every response attempt, and enforce the frozen-source check at submissions.
Those operations are already part of the reviewed procedure. No new source
change, selective replacement, or expansion of the scientific claims is
authorized by this review. No live controller was launched by this reviewer.

### Reviewed fingerprints

These identify the reviewed artifacts immediately before the source freeze.
The freeze manifest will additionally identify this completed review and the
full inherited/source inventory.

| Artifact | SHA-256 |
|---|---|
| `anticipatory_agents/navigation_fork_cases.py` | `68f250fae36a92f033720501a7f18961b0fc1d03a408f575ada685a2a5b0dd31` |
| `anticipatory_agents/navigation_fork_agent.py` | `6732706c394892c252212b5f02e9ea9f07f0af083fe577522f270723f26781dd` |
| `studies/navigation_v019_evaluation.py` | `86e59e4881361b1ac9162cdf0a8a2d952eb8b01c5a40c853c7b685177379abed` |
| `scripts/report_navigation_v019.py` | `5184d2a0205f5774c5ac837e3230dfb0175bb2ebac83a2d42546c4407a878a6e` |
| `scripts/report_navigation_v015.py` | `35b264d832ffd0c0982326d5a403b4e84863d88652703b137d5c6e8680317558` |
| `docs/V019_FORK_PROTOCOL.md` | `821d36a11607a7ccf136f685f92b7ff513bc4df5f20ceea9e6178fa992f9a4b4` |
| `docs/V019_FORK_CONTROLLER.txt` | `5c72f685e8fcaf9331174180f0fd9579ed3876ee5a0267038eedd9dfdc314878` |
| `docs/V019_FORK_ACTOR_LAUNCH.txt` | `170baeb501752d37113d9a5fe184f9e42c832ed6ea5133580729d98e8caa8ea8` |
| `experiments/navigation_v019_fork_spec.json` | `d445b151b178704b456cf1e6b44c1e7a74dceb330159d49dc41b0aeca0397af1` |
| `validation/v019-prelive.json` | `d6a2a373dbe3358283b233e61a922514ec02598b8f163c37f0f0329ae06aedd3` |
| `validation/v019-prelive-tests.log` | `f43835535e9b58d3b3e45ad891a4665ea4f15a1209ea39c3c6102f1e406ba401` |
