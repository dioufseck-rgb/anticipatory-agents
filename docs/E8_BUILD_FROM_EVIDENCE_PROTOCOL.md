# E8 — build a situated model from operating evidence

25 December 2026. **Draft for approval; offline qualification only.**

No paid API call is authorized by this document. L1 remains a feasibility result
for construction from a complete specification. E8 is a different test: whether
an LLM can construct an adequate mechanism from operational evidence, including
incompleteness and a conflict between a procedure and what actually happens.
Offline scripted artifacts are fixtures, not successful LLM builds.

## 1. Claim and unit

The capability under test is an LLM that builds an executable model, diagnoses
its shortcomings and proposes revisions. Ordinary code simulates interventions
and selects an action when the admitted model applies. The decision norm is
supplied and immutable. A computed selector by itself is a **diagnostic arm**, not
an agent. The supplied-correct-model reference is likewise a component reference,
not evidence of an autonomous modeling agent.

The primary outcome is mean realized decision cost on new operating cases,
aggregated first within each independent build lineage. An independent build
starts with a fresh context, packet and artifact directory and receives no model
or conclusions from another lineage. Revisions belong to that lineage; they are
not additional independent builds. Repeated decisions are never treated as
independent replicates.

## 2. Boundaries and roles

Separate these physical/logical stores:

1. **Public packet.** Only operational documents, records and an empty technical
   interface. This is the builder's initial evidence.
2. **Operating service.** Public observations, attempted commands, generic
   accept/reject responses, question answers and safe-trial observations.
3. **Sealed admission store.** Later operational logs and fixed scoring thresholds.
   It can return one bit per submitted candidate: pass or fail.
4. **Private evaluator.** World source, hidden parameters, omissions, outdated
   rules, hypothesis alternatives, test seeds, rule-ablation models and exact
   oracle. It never supplies model-building or admission feedback.
5. **Lineage ledger.** Immutable packet and artifact hashes, evidence receipts,
   attempt IDs, admission bits, time and resource charges.

The first offline fixture uses deterministic durations whose job-sheet estimates
are exact. Its parameter-learning difficulty therefore concerns the unreported
inspection-failure rate; it does not establish duration inference from noisy or
misleading estimates. A later noisy-duration setting requires a new freeze.

The builder receives no repository access, source retrieval tool, oracle call,
canonical simulator snapshot, true failure rate, enumerated mechanism, evaluator
score, expected trajectory or optimal action. Do not reuse L1's named behavioral
checks: names such as inspection-prerequisite or early-release and their expected
outputs disclose precisely the content E8 asks the builder to discover.

The empty model interface takes generic `context` (resource records and job
sheets), `history`, `commands`, `until` and forecast `seed` inputs and returns scenarios with
probabilities, observable events and completions. The forecast seed is not the
actual-world seed. The interface names only inputs and output serialization. It must
not enumerate the true state graph, store hidden future event times, require
particular internal phases, accept actual future failure outcomes, or offer
stubs for every hidden coupling. Observable labels in an actual operating log
are evidence; a technical field revealing an unobserved rule is leakage.

## 3. Packet construction

Generate historical operations in the private world under several imperfect
policies, including policies with different work ordering and waiting behavior.
A historical policy is a data-collection policy, not a supplied policy for the
builder. Retain failed commands, idle intervals and unfinished jobs. Do not
select only successful or especially revealing operations after looking at
candidate results.

The public logger may record timestamps, job/asset identifiers, operator
commands, visible activity starts/finishes, recorded inspection results, observed
resource occupancy and generic rejection codes. It must not record future phase
ends, internal event queues, hidden outcome streams, true parameters, evaluator
annotations, complete legality lists or explanatory exception strings. Record
source IDs and recording time so a model can cite evidence. Operational records
must not imply that an unobserved state was directly measured.

Write procedures as separately authored document fixtures. Do not render them
by pretty-printing the hidden world's rule dictionary. An evaluator-only manifest
lists every deliberate omission, stale statement and unrecorded variable, its
source and affected period. A human review checks that the documents sound like
plausible working instructions and that the stale statement is not conspicuously
marked as the trick.

Split each history by time, by whole operation/session: earlier records for
building, later records for admission. No row from the same operation may cross
the split. Freeze a still later, disjoint set for final operating evaluation.
Do not tune admission thresholds or case selection on builder performance.

Freeze and SHA-256 hash the complete public packet and each sealed companion
before any builder invocation. A manifest records exact byte hashes, split
boundaries and generator/configuration version. A deterministic regeneration
check must reproduce those bytes. Reject overwrite or mutation of a frozen
packet. The visible packet does not include sealed file names that disclose
mechanisms, an omission inventory, repository URLs, world seeds, or hypothesis
variant labels. Use opaque packet IDs; do not label a builder input “condition C
with an outdated rule.” The evaluator keeps the A–D mapping.

## 4. Four evidence conditions

Common to A–D: current asset/staff/open-job/due-date records, the principal's norm,
the public console interface and the empty technical model interface. These
common records are part of the declared evidence, not hidden scaffolding.

| Condition | Additional evidence | Interactive allowance |
|---|---|---|
| A | Procedures only; no historical event logs | None |
| B | Historical building logs only; no procedures | None |
| C | Procedures and building logs, including one outdated procedural rule | None |
| D | Same initial packet as C | Fixed question and safe-trial allowance |

A must not quietly receive a rule-complete procedure. C/D must not identify the
outdated statement for the builder. The evaluator records which ambiguity each
condition leaves unresolved. Compare conditions within matched packet blocks,
while keeping builder contexts and artifacts separate.

Proposed D allowance: **four questions and two safe trials per lineage**, shared
across building, diagnosis, revisions and operation. Every attempted question
or trial consumes an allowance, including invalid requests and unknown answers.
Each trial is at most eight commands and thirty simulated time units. The trial command vocabulary is the same operating console interface.
No resetting the allowance on a revision or new operating case.

Answers come from a fixed, pre-hashed operator/source bank, not a second LLM
with access to the oracle. Some requests return “I don't know”; a request for the
complete mechanism must not be answered. The response returns only the chosen
answer, provenance and a charge receipt. It does not expose alternate questions,
source-bank categories, internal matching rules or a complete menu of hidden
mechanisms. Trials use fresh isolated equipment/jobs in the private world and
return the same public logging projection as historical operations.

Charge **one synthetic loss unit per attempted question and five per attempted
trial**, as well as recording trial time and API work. Keep operational cost, API dollars,
wall time and evidence-acquisition charges separate in primary reporting. Any
combined economic norm needs a principal-approved conversion fixed in advance.

## 5. Required artifact

Every submitted candidate contains:

- Executable model code supporting simulation through the empty public interface.
- Estimated parameters, units, point estimates and uncertainty intervals or
  distributions, including their method and evidence support.
- Assumptions marked **documented, observed, inferred or unknown**, each with
  operational source IDs and scope. A statement inferred from a rejection is not
  labeled documented.
- Conflicts between documents and logs, both supporting sources, and the model's
  provisional resolution. “No conflict found” is allowed and evaluated.
- A statement of where the model declines to apply, and the resulting fallback.

Absence of a rule is not automatically proof that the rule does not exist. Models
may preserve alternatives or mark uncertainty. Parameter intervals must not be
fabricated as calibrated merely because they have a 95% label. Score both their
coverage and width over independent packets.

Models should use native PythonPDEVS dynamics for the intended publication
formalism. A public generic technical check may require a PythonPDEVS atomic or
coupled model, but must not require the hidden world's component decomposition.
An engine wrapper that only replays a precomputed answer is not qualifying DEVS
construction. Source review is about technical semantics, not whether the code
matches hidden rules.

## 6. Admission — evidence only

Admission may inspect executable validity, public technical interface compliance,
known constraints grounded in that condition's evidence, and predictions of
sealed held-out operational logs. It must not consult the exact oracle, hidden rule manifest, intended mutant
label or post-admission decision evaluator when deciding admission. The offline
trusted loader necessarily instantiates each supplied fixture as the candidate
being tested; this does not permit the gate to use that fixture's label as a
pass/fail shortcut. Every candidate is scored by the same evidence-only predicate.

Known constraints are derived only from public records/procedures or generic
invariants of the interface. The gate cannot add a true resource-coupling rule
that the packet never supplies as a purported universal invariant. Contradictory
procedures are not enforced as truth over contrary observations.

The held-out task supplies only an observed prefix and public command/forecast
request. The candidate predicts subsequent observable records or their
probability distribution; the target rows remain sealed. Use proper scoring for
stochastic results and an explicitly fixed timing tolerance. A fresh candidate
process is used for each evaluation; held-out rows and candidate predictions are
not returned to the builder. Artifact mutation is forbidden during admission.

There are **three candidate submissions maximum per lineage**, including the
initial build. The held-out gate returns pass/fail only. Do not return failing
row IDs, error magnitudes, hidden constraints, expected output, stack traces or
partial aggregate scores. All attempts and feedback bits are retained. At most
three adaptive bits are information from admission, and must be reported as such.
An unknown observation that makes a forecast impossible counts according to the
frozen abstention rule; it is not silently removed from the denominator.

The initial offline gate configuration is fixed in
`studies/build_evidence_e8/admission.py` before fixture qualification:

| Gate criterion | Threshold |
|---|---:|
| Minimum scored command windows | 12 |
| Fraction of windows with observed-bag probability ≤ 1e-12 | 0 |
| Mean negative log probability of observed bag | ≤ 0.35 |
| Mean multicategory Brier score | ≤ 0.25 |
| Maximum candidate submissions per lineage | 3 |

A window starts at an observed command and ends before the next command; the
candidate receives the preceding history, that intervention and forecast horizon.
Independent notifications at the same timestamp are treated as an unordered bag.
Timing matches exactly in this initial deterministic-duration, exact-clock
fixture; this is not a tolerance suitable for noisy real clocks. Scores include
all eligible windows, including deterministic windows. Passing their aggregate
threshold does not by itself demonstrate calibrated failure-rate uncertainty.
Parameter calibration is separately measured by the evaluator over lineages.
The zero-support rule can reject a correct mechanism represented by a small
Monte Carlo sample that misses a rare outcome. The current supplied fixtures
enumerate possible outcomes. This gate therefore qualifies the declared small
forecast-distribution interface, not every possible simulation representation;
its treatment of sampling error must be approved before live construction.

The public technical checks enforce finite values, nondecreasing times, forecast
bounds, identifiers present in supplied records, probability normalization and
artifact/assumption serialization. They do not secretly enforce a missing
resource rule. No oracle-derived expected output enters admission. Detailed
metrics and exceptions remain private, while the builder sees only the admission
boolean. Fixture qualification must report the actual correct/missing/invented
results even when a defect passes. Do not adjust these thresholds after inspecting
live candidates; a new threshold requires a new approved protocol and packet
version.

Execution checks do not establish security isolation. The current L1 loader is
trusted local Python and is not a sandbox. E8's offline scripted fixtures may be
trusted code. **Live execution of generated code stays blocked** until a tested
restricted runner gives the candidate no repository, evaluator, network or
credential access and applies resource limits. A temporary directory, Python
`-I`, AST scanning, or `trusted_code=True` alone does not meet that requirement.

## 7. Selection, comparators and equal evidence

When the model applies, code computes option consequences and selects under the
fixed norm. Log which predictions led to the choice and which model version was
used. Define an evidence-only fallback before evaluation for non-admission,
abstention, invalid actions and model runtime failure. Include fallback outcomes
in the primary lineage score; do not report only successfully admitted builds.

Within every condition, all agents receive identical initial evidence and the
same question/trial allowance. They may choose different requests; those choices
and costs are part of agent behavior. Compare:

1. Direct LLM, low effort, with persistent factual notes.
2. Direct LLM, high effort, with the same notes and tool allowance.
3. Conventional fitting of durations/rates to a **supplied fixed structure**.
   State that structural advantage explicitly. Fit only to accessible evidence;
   a missing duration or rate must not be filled with the hidden true value.
4. A simple rule tuned only on the building logs and available procedures, with
   a fixed separate tuning protocol. Do not tune it using sealed admission or
   final evaluation outcomes. Where A has no logs, declare the preset rule rather
   than claiming it was fitted to unavailable data.
5. Supplied correct model as an upper component reference, explicitly advantaged
   by correct structure and parameters. It is exempt from the evidence-only
   building claim, not falsely presented as an information-matched agent.

Report computed selection separately as a diagnostic. Use matched public
operating cases and outcome streams after construction; actual future outcomes
and seeds stay unavailable to all decision makers. The exact oracle supplies
post-hoc scoring only, after candidate artifacts and all decisions are frozen.
The building/admission service must have no path to those scores.

## 8. Required offline gates before paid work

### G1 — identifiability

The initial evaluator-only controlled family is:

| Variant | Diagnostic difference |
|---|---|
| H0 | Correct workshop mechanism |
| H1 | Omits shared-technician contention |
| H2 | Omits the clearance prerequisite: processing completion becomes job completion and frees the machine |
| H3 | Omits inspection failure and the resulting rework/reinspection path |
| H4 | Invents technician occupancy during automatic processing |

H2 is a **compound clearance/early-completion defect**, not a clean isolated test
of machine occupancy. H4 is an invented-rule negative control rather than a
missing true rule. These labels and descriptions never enter builder packets.


For every packet and hidden rule, publish an evaluator-only witness table:
which accessible observation or question/trial could discriminate the true rule
from named alternatives, whether such a witness is actually present, and which
alternatives remain observationally equivalent. Demonstrate witnesses by replay
or an explicit pair of alternative worlds producing the same accessible data.

Finite logs cannot prove identification against every conceivable mechanism.
State the controlled hypothesis family and distinguish logical identifiability,
finite-sample statistical evidence, and observed parameter support. Zero failures
in a short log does not identify a zero failure rate. A rule unused under every
historical policy is not identifiable merely because it exists in source code.

### G2 — decision relevance of each rule

For each omitted-rule diagnostic, freeze the same planner, action budget and
parameters and change one mechanism. Run the resulting policy in the unchanged
true world on held-out new cases. Report paired realized cost, rejected commands,
unfinished work and the cases where the omission helps. Do not merely compare
model prediction error or compare against a model's own invented world.

The initial frozen engineering screen uses **12 two-job cases**, seed 918200
onwards, four candidate command scripts per case (two job orders × check-first
or start-first), horizon 24, rejection charge 0.05 and unfinished-job charge 100.
Each missing-rule variant must have mean expected excess cost of at least **0.25
loss units** versus the correct model's selected script and be worse on at least
**two of the twelve cases**. These are diagnostic headroom criteria, not a
statistical confirmation of an operating population. Report every failing rule.

The candidate selects a script from its own forecasts before the private scorer
runs. The evaluator then computes exact expected script cost by enumerating
outcomes in the independent calendar oracle. This isolates model consequences
from inspection luck. Report the best available script separately from the
correct model's choice. The global dynamic-programming reference minimizes
weighted tardiness alone; because the finite-script norm also charges rejection
and unfinished work, do not subtract the two as matched-norm regret or use that
global reference as the denominator of a percentage claim.

A targeted witness scenario may show existence of a consequence but does not
replace population-level headroom. The finite-script diagnostic does not by
itself establish the full live primary endpoint. The separate receding-horizon
fixture loop must also be qualified before it becomes an operating adapter.
Larger five-job screening, the full proposed closed-loop primary and a stronger
log-supported rule comparator remain separate qualifications if the delivered
code only demonstrates this small engineering screen.

### G3 — scripted end-to-end qualification

Run a correct model, a missing-rule model, and an invented-rule model through
packet loading, artifact submission, capped admission, fallback/selection and
post-hoc evaluation. Keep every attempt. Fixtures may use evaluator knowledge
because they test plumbing, but that privilege must be explicit and never copied
into builder input. The intended result is not “all wrong models are rejected”:
if evidence cannot expose a defect, admission may pass it and final cost should
reveal the limit. In particular, the gate must not magically reject an
unidentifiable rule using hidden truth.

Add adversarial leakage tests: hidden canaries, exception redaction, future-time
and outcome omission, public-file allowlists, sealed-file denial, stable hashes,
time-split disjointness, question/trial accounting, constant feedback vocabulary,
and oracle-score noninterference. Change evaluator truth/scores while holding
public evidence and candidate predictions fixed; admission must not change.

### G4 — sample size, caps and stopping

Proposed development pilot: twelve independently generated packet blocks, all
four conditions, and one fresh build lineage per block/condition: **48 builds**,
or twelve per condition. Do not substitute twelve repetitions on a single
packet. Each frozen build is reused over eight new operating cases. This pilot
is for feasibility, attrition and variance, not a confirmation claim.

Proposed main study: thirty new packet blocks × four conditions = **120 builds**,
each reused over eight new cases. Baselines are matched by block/condition, with
independent LLM sessions and equal evidence budgets. Packet blocks, rather than
pooled decisions, are the resampling clusters; lineages are the construction
unit. Freeze all final seeds before the first main build. The pilot is excluded
from the main study. If pilot variance makes this design underpowered, propose
a new fixed sample size before examining main outcomes.

Proposed financial caps: **$500 pilot aggregate**, then **$2,000 main aggregate**
only under separate approval. These are hard ceilings, not price forecasts or
promises of completion. They include all charged agents and baselines, not just
builders. Confirm the provider/model quote before any paid call; reserve maximum
bounded output/input cost before submission and retain unknown usage reservations.
Report per-lineage construction and recurring operating API costs separately.
All abandoned builds consume the count and budget. The first approved paid
stage must price a bounded subset of builders and comparator episodes inside
this cap, then check whether the planned remainder fits. The many direct-high
comparator episodes can exhaust the cap even if building is inexpensive. Do not
raise the ceiling or omit expensive assigned comparators to force completion;
return a revised cost forecast and request a new cap if necessary.

Primary confirmatory region proposed for approval: D, the evidence-plus-interaction condition. Require
at least 75% of its independent builds to be admitted within three attempts, and
at least 10% lower mean lineage operating cost than both high-effort direct
reasoning and the log-tuned rule, with two family-adjusted paired confidence
intervals wholly below zero. Use 10,000 cluster-bootstrap draws over packet blocks with a fixed preregistered
analysis seed, preserving conditions/lineages and treating baselines consistently;
Bonferroni-adjust the two primary comparator intervals to familywise 95%. This is a proposed
claim criterion, not a power calculation. Report C, A and B whether favorable or
not; do not promote whichever condition wins after the fact. Report the
conventional fixed-structure baseline and supplied reference without hiding their
information advantage. Parameter calibration, recovered rules and prediction
scores are secondary diagnostics, not substitutes for decision cost.

Stop for any leakage, changed frozen bytes, oracle-to-admission feedback,
unauthorized source access, safety/isolation failure, unknown submission outcome,
or aggregate budget exhaustion. Keep partial and unstarted assignments explicit.
Stop a lineage after three non-admissions, exhausted evidence/API allowance or
unrecoverable artifact execution failure and use the declared fallback. Do not
stop the main study early because an interim result is favorable. A pilot with
no adequate built models, severe leakage or no decision headroom triggers protocol
revision and a new approval, not an unannounced expansion.

## 9. Measures and audit

Report by lineage and condition: all-in operating outcome including fallback;
which rules were recovered, missed or invented using a blinded post-hoc rubric;
parameter error, uncertainty coverage/width and calibration; held-out predictive
scores recorded privately by the gate; admission rate over every assigned build;
API usage, build/diagnosis/revision/decision time, questions and trials attempted,
and model reuse count. Preserve separate physical and deliberation clocks.

Do not score only source-code keywords as rule recovery. Use behavior under
interventions plus a semantic audit, with uncertain judgments recorded. A
prediction-correct model may encode an alternative but adequate mechanism. Exact
oracle regret and hidden-parameter errors are evaluator-only outcomes and never
become future builder feedback within this study.

## 10. Approval decisions and current status

Before any paid call, approve or revise:

1. The evidence world, target-rule family, omissions and stale procedure after
   reviewing one packet and the G1/G2 results.
2. Four questions/two bounded trials, three admission submissions, fixed numerical
   admission thresholds and fallback norm.
3. The proposed 48-build pilot, model/reasoning configuration and $500 ceiling.
   The 120-build/$2,000 main study requires a second approval after the pilot.
4. The interpretation criteria, particularly the D primary region and explicit
   fixed-structure advantage of the conventional comparator.

## 11. Offline qualification and remaining execution blockers

The implementation is in `studies/build_evidence_e8/`:

| File | Role |
|---|---|
| `packet.py`, `evidence.py` | Historical native-world operation, observable-only export, temporal split, byte freeze, fixed-source questions and safe trials |
| `public_interface.py.txt` | Empty forecast contract, without the true mechanism |
| `runtime.py` | Artifact/forecast validation; only exact trusted fixture sources can execute |
| `admission.py` | Evidence-only sealed-log scoring and capped boolean feedback |
| `fixtures.py` | Evaluator-only native PythonPDEVS qualification models |
| `evaluator.py` | Computed-selection diagnostics, post-selection oracle scoring, log-based fits/cost tuning and scripted receding operation |
| `qualify.py` | No-API orchestration, source freeze, identifiability, gate/operation and omission checks |

The example's building evidence has twelve operations under three historical
policies and six later sealed operations. In the final offline
qualification, the correct fixture supported all 338 building windows. H1, H2,
H3 and H4 had zero support on 6, 15, 7 and 114 windows respectively. Thus B/C/D
distinguish those supplied alternatives in this example; A does not identify the
three omitted mechanisms. This is a controlled-family result, not proof that
there is a unique model of the world or that the true failure rate is known.

D adds no structural identifiability over C in this example. To test the value of
questions and trials themselves, approve a separately frozen less-informative
packet regime before live construction. Otherwise treat D as a permitted
interaction condition whose extra evidence may be unnecessary, and report that
null possibility rather than guaranteeing a benefit.

Across the twelve two-job diagnostic cases, mean exact expected script cost was
18.490 for the correct fixture, 19.527 without technician contention, 19.302
without clearance (early completion), 19.302 without failure/rework, and 19.007 with
invented technician occupancy during processing. The three omission screens
passed their frozen engineering criterion. These are costs of the selected
finite scripts, not newly built-agent performance or the planned five-job
primary result. The fixed-structure fitted-parameter reference averaged 18.517. A separate
cost-tuned rule averaged 18.540: it selects among due-date, weight and short-work
priorities using only historical job sheets and a fixed-structure model whose
rate is fitted to the building logs. Its structural advantage is explicit; this
is a small three-rule grid, not exhaustive tuning. The imitation-fit rule is
retained separately. Neither uses oracle or held-out outcomes during tuning.

The correct fixture passed the 185-window sealed admission evaluation; the
missing and invented fixtures were rejected. A scripted receding-horizon loop
also exercised the admitted correct artifact and the declared fallback after
non-admission. The qualification used no paid API call and tested no LLM build.
Detailed active evidence is retained at:

- `results/e8/qualification-003/summary.json`
- `results/e8/qualification-003/identifiability.json`
- `results/e8/qualification-003/headroom.json`
- `results/e8/qualification-003/scripted_pipeline.json`

The active qualification-003 includes forecast-validation hardening and the
log-fitted cost-tuned rule. Earlier 001/002 archives remain engineering preflights,
not independent builds. All 28 focused tests pass. Final review packet: 
`results/e8/example-packet-003`; builder-only ZIP: 
`results/e8/E8_Example_C_Public_Packet.zip`. The complete offline account is
`results/e8/E8_OFFLINE_REPORT.md`.

**Approval at this point is approval of the design, not authorization to begin
paid execution immediately.** The following remain blocking engineering work:

1. A validated isolated worker for generated candidate code. The current loader
   deliberately refuses non-fixture source; it is not a sandbox and does not
   claim to execute arbitrary LLM-built models safely.
2. Complete evidence-only five-job primary/comparator adapters over all eight
   new cases per lineage, including fallback and question/trial accounting.
   The small scripted loop is an engineering check, not the complete study.
3. Bounded cost calibration for the proposed model/configuration and all paid
   comparators within the approved aggregate ceiling, followed by a frozen
   main-run power/sample-size decision after the pilot.

All such adapters must pass the same leakage boundary and scripted end-to-end
qualification before a live run. No evidence here establishes that an LLM agent
can build a model from operating evidence. That claim must wait for completed,
audited live construction and operating runs.
