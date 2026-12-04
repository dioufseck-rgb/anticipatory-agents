# V0.8 independent postrun claim audit

## Disposition

**Accepted as a bounded feasibility and mechanism demonstration.** The recorded
fresh LLM episodes, deterministic ordinary comparisons and local frozen
continuations support the numerical findings below. They support separate
terrain/execution diagnosis and the behavioral effect of recompiling corrected
models in this constructed task. They do not establish a general LLM advantage,
human biomechanical validity, consciousness, or a benefit caused by explicit
self-reference.

This audit inspected all four completed private/public LLM records, their
diagnostics and actual revision actions; `results-contact/results.json`; the
recorded replay checks; `validation/v08-postrun-validation.json`; and
`validation/v08-audit-note-provenance.json`. It did not modify the runtime,
controller protocol, cases, source freeze or episode traces. It did not execute
fresh LLM trials or rerun the physical simulator. The separate independent
validator is the evidence for exhaustive numerical/hash checks.

## Actual LLM results

| Condition | Arrival (ms) | Contacts | Exact compiled contact expectations | Recoveries | Diagnostics | Revision actions | Plan installations |
|---|---:|---:|---:|---:|---:|---:|---:|
| Clean | 6,080 | 12 | 12 | 0 | 0 | 0 | 1 |
| Terrain | 7,090 | 12 | 11 | 1 | 1 | 1 | 2 |
| Body | 6,258 | 12 | 11 | 1 | 1 | 1 | 2 |
| Both | 6,354 | 12 | 11 | 1 | 1 | 1 | 2 |

All four reached the goal within the 20,000 ms deadline. There were 55 accepted
decisions and no rejected decisions. Each error case used exactly one local
height scan, not a body probe or two compulsory diagnostics. All runs retained
fast gait. The replans retained the same remaining XY route while recompiling
the vertical commands.

The first four contacts in each error run had zero residual. The fifth contact
was 40 ms late in the terrain case, 40 ms late in the body case, and 80 ms late in
the combined case. Each incurred one 600 ms synthetic recovery pause. A 250 ms
height scan at `(4,5)` followed. The actual edits were:

- Terrain: change owned height `(4,5)` from 48 mm to the observed 40 mm; retain
  the zero body-bias estimate.
- Body: retain the locally confirmed height estimates; change body bias from
  zero to the inferred +8 mm.
- Both: make both of those edits in one revision action.

The scan observed both endpoints of the preceding stride. Each controller's
revision rationale explicitly conditioned its inference on the heights remaining
unchanged between the contact and scan. The recorded contact equation supports
the stated inference under that condition. All seven contacts after each replan
were on time: 21 post-correction contacts in the three actual LLM episodes.

These were local terrain repairs. The other depressed cell, `(4,3)`, remained
unobserved and incorrect in the owned height model in the terrain and combined
LLM cases. Accurate subsequent contact on the executed lower route does not
validate the entire height field.

## Two different prediction records

The runtime committed 48 command-level contact expectations, one before each
physical step. Of these, 45 matched exactly and three missed by 40, 40 and 80 ms.
The total absolute error was 160 ms; the mean over all 48 contacts was 3.333 ms.

The LLM also supplied 46 optional predictions of the next contact residual:
12 in the clean case, 12 in the terrain case, 11 in the body case and 11 in the
combined case. All predicted zero residual. Forty-three matched exactly and the
same three unexpected contacts missed. Two contacts inside two-step advance
actions had no separate optional prediction. The mean absolute error over the
46 optional predictions was approximately 3.478 ms. Those two absent predictions
must not be counted as successful verbal forecasts.

The mandatory expectation is the nominal 300 ms contact that the compiled
inverse command aims to produce. The vertical command depends on the owned
terrain and body estimates. The optional verbal anticipation is recorded and
scored, but does not itself change the command, planner, or recovery rule. Thus
the causal evidence concerns model-dependent prepared actions, not a causal
benefit from writing a prediction or a rationale in language. The LLM did not
discover the supplied dynamics equation or invent a new model family; it revised
parameters in the supplied representation and coordinated explicit replanning.

## Comparisons with ordinary control

| Condition | LLM (ms) | Adaptive rule (ms) | Fixed fast (ms) | Fixed cautious (ms) | Privileged current truth (ms) |
|---|---:|---:|---:|---:|---:|
| Clean | 6,080 | 6,080 | 6,080 | 8,800 | 6,080 |
| Terrain | 7,090 | 7,090 | 7,280 | 8,800 | 6,144 |
| Body | 6,258 | 6,258 | 10,880 | 8,800 | 5,312 |
| Both | 6,354 | 6,354 | 10,280 | 8,800 | 5,376 |

All 16 control episodes succeeded. The LLM exactly matched the public-evidence
adaptive rule on arrival time, contact errors, recoveries, diagnostics and
revision/install counts in every condition. The ordinary rule used the same
budget and performed the same single-scan algebraic diagnosis. The four-way
comparison therefore supports feasibility and ordinary-control parity in these
cases, not an LLM-specific performance advantage.

The fixed-fast controller also succeeded in every condition. Its recovery counts
were 0, 2, 8 and 7. Correction improved task time and prediction quality; it was
not necessary for goal feasibility under this pilot's forgiving recovery rule
and deadline.

The fixed-cautious policy incurred no recovery in any condition while retaining
mistimed contacts in the three error conditions. Its mean absolute contact
errors were respectively 0, 10, 20 and 30 ms. It selected the eight-move direct
route, whereas the fast policy selected the twelve-move gentle route. The
fixed-cautious versus fixed-fast comparison combines gait and route changes;
it is not an isolated causal test of the support window.

The current-truth reference receives full current terrain and bias without
ordinary diagnostic time/count charges. It is a separately labeled privileged
reference, not an information-matched competitor or a proven optimum. Its
event provenance includes special truth insertion and is not the ordinary
bridge transcript replay mechanism used for the LLM records.

## Local matched continuations

There were three qualifying checkpoints, all at 3,234 ms and position `(4,5)`,
after the scan and model revision but before factual replanning. Each branch
continued for seven contacts. There are 15 deterministic branch continuations,
not 15 fresh LLM trials. All 15 branches reached the goal.

| Factual condition | Current models + replan: remaining time (ms) | Retained old commands: remaining time (ms) | Current / retained recoveries | Time saved locally (ms) |
|---|---:|---:|---:|---:|
| Terrain | 3,856 | 4,296 | 0 / 1 | 440 |
| Body | 3,024 | 7,896 | 0 / 7 | 4,872 |
| Both | 3,120 | 7,296 | 0 / 6 | 4,176 |

The terrain-only checkpoint's prior-body branch is an exact null comparison,
because the body model had not changed. The body-only checkpoint's prior-terrain
branch is likewise a null comparison. These ties should remain visible rather
than being treated as additional model effects.

The combined checkpoint provides the clearest cancellation example:

| Models used for continuation | Subsequent contact errors (ms) | Remaining time (ms) | Recoveries |
|---|---|---:|---:|
| Both corrected | 0, 0, 0, 0, 0, 0, 0 | 3,120 | 0 |
| Correct body, prior terrain | −40, 0, 0, 0, 0, 0, 0 | 3,624 | 1 |
| Correct terrain, prior body | 40, 40, 40, 40, 40, 40, 40 | 8,056 | 7 |
| Both prior models | 0, 40, 40, 40, 40, 40, 40 | 7,296 | 6 |
| Retained installed commands | 0, 40, 40, 40, 40, 40, 40 | 7,296 | 6 |

Both prior errors cancel on the first exit contact. A single on-time contact
would wrongly suggest the problem had gone away. The subsequent six contacts
expose the remaining movement error. Correcting terrain alone can temporarily
worsen performance relative to leaving both estimates wrong: it removes that
first cancellation while leaving the body estimate uncorrected. Here its full
continuation takes 760 ms longer and incurs one extra recovery. Correcting both
models gives the best of these five tested continuations.

These checks hold the checkpoint and future physical rules fixed and change
which models compile the prepared commands, or retain the older commands. They
support a local effect of those preparations. They do not rerun future adaptive
decision-making, isolate every possible alternative controller, or show that
both explicit model labels are necessary for all successful control algorithms.

## Slopes affect the declared planning problem

Under the common supplied height and zero-bias models, duration-aware planning
chooses twelve moves with a predicted duration of 6,080 ms. Minimizing grid moves
chooses the eight-move direct route, whose correctly compiled commands have a
predicted duration of 6,400 ms. This is a controlled comparison within the
declared quadratic command-time cost. It is not a measurement of human metabolic
efficiency or a claim that a longer gentle route is always preferable.

## Validation and provenance

All four recorded LLM bridge replays matched their saved requests, responses,
results and final states. The independent algebra/record/hash validator reported
no failures across 224 physical contacts in the 20 full trajectories and 105
contacts in the 15 branches. These counts include deterministic comparisons and
repeated factual continuations; they are not independent environment samples.
The validator also verified 25 frozen files, 90 preserved prior Python files,
and the exact V0.7 archive SHA256.

A concurrent readiness-only edit changed the audit document 18 seconds after
the freeze. The collector caught the changed hash before running ordinary
controls. The updated wording was preserved in
`docs/CONTACT_AUDIT_READINESS_ADDENDUM.md`; the exact original audit bytes were
recovered and matched the pre-existing frozen hash before restoration. The
freeze record was not rewritten. No runtime, cases, scoring, controller protocol,
episode traces or experiment logic changed. No fresh episodes were restarted.
The event and recovery are disclosed in
`validation/v08-audit-note-provenance.json`. Claims of frozen runtime/protocol
are supported; an unqualified claim that no frozen document was ever touched
would be inaccurate.

The prefreeze suite recorded 454 passing tests. UI DOM-harness checks and visual
inspection of exported figures are separate artifact checks; this audit does
not certify browser CSS/layout rendering.

## Claims to retain and claims to exclude

Retain the result that an LLM can inspect a mismatch, use independent physical
evidence to revise the appropriate supplied model parameters, and explicitly
recompile actions that prepare subsequent contact accurately in this task.
Retain the result that model revision without command replacement would leave
the older preparation in force. Retain the cancellation result and the local
time/prediction improvements, including the partial-correction adverse effect.

Exclude claims that the LLM outperformed the ordinary adaptive rule, that
correction was required for goal success here, that the complete terrain model
became correct, or that every optional verbal forecast was recorded. Exclude
claims of human millimetre thresholds, actual falls or balance control, learned
cross-world transfer, changed LLM weights, discovered physics, consciousness,
or a tested causal benefit from explicit self-reference. One constructed world
and one fresh context per condition remain the experiment's sampling limits.
