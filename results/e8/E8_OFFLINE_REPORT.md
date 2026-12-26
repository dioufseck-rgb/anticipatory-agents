# E8 offline evidence-building package

25 December 2026. No paid API calls. No LLM-built model was tested.

## What is delivered

- Protocol: `docs/E8_BUILD_FROM_EVIDENCE_PROTOCOL.md`.
- Implementation: `studies/build_evidence_e8/` (packet, evidence, runtime,
  admission, evaluator, scripted controls and offline qualification runner).
- Public-only example: `results/e8/E8_Example_C_Public_Packet.zip`.
- Active complete qualification: `results/e8/qualification-003`.
- Tests: 28 passed; complete output in `results/e8/offline-tests.log`.

This is offline infrastructure and a protocol for approval. L1 remains the
complete-specification feasibility result. Generated candidate execution is
disabled until a separately tested isolated worker exists. The current worker
accepts only exact, supplied fixture artifacts. It must never be represented as
a general sandbox or a successful evidence-only build.

## 1. Evidence and identifiability

The review packet has 12 building operations and six later admission operations,
with no operation crossing the split. Its building logs contain 799 records,
including 194 attempted commands, 61 generic refusals, 73 inspection results
and 60 completed jobs. The 13 failures occurred among 60 first inspections;
73 includes repeat inspections. Current job sheets disclose nominal work times,
which equal deterministic durations in this version. They do not disclose
activity ordering, resource couplings or failure probability.

The procedures were authored separately, with omissions and one stale statement
listed only in the evaluator companion. Public exports contain no world source,
canonical state graph, future event deadlines, hidden outcomes, true rate,
optimal action or evaluator score. Tool refusals do not reveal exception reasons.
Questions use a frozen answer bank and deterministic topic routing, including
unknown answers. Every attempted question and trial is charged, including invalid
or unknown requests. D allows four questions and two trials, at one and five
synthetic loss units respectively; each trial allows at most eight commands and
30 time units. These charges are recorded separately from API dollars.

All files are hashed before export. Final packet freeze:
`2cdac5c9518087eb1351fba0132bce89410a8ed924edbc4d81b94f001bc6532c`.
Earlier packet versions and qualification runs are retained engineering
preflights, not additional independent builds. The public ZIP contains exactly
seven condition-C files and excludes every evaluator-only file. Evaluator
companions and the report itself must never be supplied to a builder.

| Condition | Supported identification in this example | Still unknown |
|---|---|---|
| A: procedures only | Generic commands, resources, job commitments and documented non-preemption | Three tested mechanisms and failure probability |
| B: logs only | All three mechanisms distinguishable within H0–H4 | Exact rate, stationarity, universal independence, mechanisms outside the family |
| C: logs + stale procedure | Same witnesses; observed records contradict the stale clearance statement | Same statistical and structural limits |
| D: C + inquiry | Same initial identification as C; inquiry budget is available | No additional identifiability is demonstrated by this example |

Over 338 building windows, the correct model assigns nonzero support to every
observation. The four defective controls have 6, 15, 7 and 114 unsupported windows
respectively. Those are counterexamples to these particular controls, not proof
that a unique mechanism follows from finite records. In particular, observing
no second-inspection failures does not establish that they can never happen.

The conventional estimator obtains 13/60 = 0.2167 with a Wilson 95% interval
[0.1312, 0.3362]. The evaluator-only true rate is 0.30, inside that interval;
absolute error is 0.0833. One interval covering truth is not a calibration study.
The builder never receives the evaluator rate.

## 2. Does a wrong model change decisions?

A frozen diagnostic screen uses 12 new two-job cases and four generic console
sweep plans per case. Supplied model forecasts choose a plan first. The independent
calendar oracle then computes its exact expected operating cost over all outcomes.
The correct native model agrees with that oracle. The success threshold was fixed
before the screen: each omitted mechanism must cause at least 0.25 extra mean
cost and worsen at least two cases. All three omissions clear it.

| Model used for computed selection | Mean cost | Excess over correct | Cases worse |
|---|---:|---:|---:|
| Supplied correct fixture | 18.4900 | 0.0000 | 0/12 |
| Missing shared technician constraint | 19.5267 | 1.0367 | 6/12 |
| Missing clearance prerequisite | 19.3017 | 0.8117 | 5/12 |
| Missing inspection failure/rework | 19.3017 | 0.8117 | 5/12 |
| Invented processing-staff occupancy | 19.0067 | 0.5167 | 2/12 |
| Fixed structure, rate fitted to building logs | 18.5167 | 0.0267 | 1/12 |
| Three-rule grid, cost-tuned on log-fitted model | 18.5400 | 0.0500 | 1/12 |

Cost here is weighted tardiness plus 0.05 per refused command and 100 per
unfinished job at time 24. The global dynamic-programming optimum retained in
the machine-readable output uses tardiness alone; it is not a matching denominator
or regret baseline for this mixed-cost diagnostic.

H2 removes the whole clearance prerequisite, including early completion and
release. It is not a clean ablation of machine occupancy alone. The fitted model
and cost-tuned rule have a declared structural advantage: supplied structure,
rate estimated from building logs, work estimates from job sheets. The rule tunes
only a three-priority grid (due date, weight, short work), by model-predicted cost
on the historical job sheets; no held-out outcomes or oracle scores enter tuning.
The behavioral-imitation rule is retained separately in the JSON output.

The strong conventional controls almost tie the correct model here. This
small screen establishes that omission errors matter, not headroom for beating
those baselines in the planned five-job primary study. It is a computed-selection
diagnostic, not an agent experiment.

## 3. Scripted build → admission → operation

The full scripted check constructs artifacts with executable native PythonPDEVS
models, uncertainty metadata, assumptions and conflicts; freezes their source;
submits them to admission; and runs a public-record receding-horizon operating
loop. Wrong models are not silently replaced with a perfect model: rejected
builds use the same declared simple console-sweep fallback.

| Control | Admission | Operating route |
|---|---|---|
| Correct | Pass | Validated forecasts and computed selection |
| Missing shared technician | Fail | Declared fallback |
| Missing clearance | Fail | Declared fallback |
| Missing failure/rework | Fail | Declared fallback |
| Invented processing-staff requirement | Fail | Declared fallback |

These are five supplied controls, not five successful independent LLM builds.
The loop is an engineering demonstration on one new operating case. It does not
validate the complete five-job primary experiment or live diagnosis/revision.

The gate reads no oracle source or score. It checks executable/serialization
contracts, known public resource/commitment consistency, and predictive fit to
sealed later logs. Forecast horizons are fixed at 0 or 1 time unit: target event
times are not used to choose a candidate's forecast horizon. The builder sees
only `{"admitted": true}` or `{"admitted": false}`, with three attempts per lineage.
Detailed metrics remain in the sealed evaluator directory.

Fixed thresholds: at least 12 windows, zero unsupported windows, mean log loss
≤0.35, and mean Brier loss ≤0.25. The correct control passes all 185 windows with
mean log loss 0.0752 and Brier 0.0541. The gate is deliberately narrow: whole-window
scores include many deterministic observations, and zero-support rejection can
penalize finite Monte Carlo forecasts. Passing is neither a parameter-calibration
certificate nor a guarantee of good decisions.

## 4. Planned live sample, cost and stopping rules

Proposed pilot: 12 independent packet blocks × four conditions = 48 independent
build lineages, with eight new operating cases per lineage. Revisions remain
within their original lineage. Main study: 30 blocks × four = 120 lineages, only
under separate approval. Cases and decisions are not the inferential unit.

Proposed hard caps are $500 for the pilot and $2,000 for a later main study.
These are caps, not cost estimates or guarantees of completion. A small staged
pricing/calibration tranche must precede committing the remaining sample; every
assignment stays counted if a ceiling or stopping rule ends collection.

Admission attempts, questions, trials, builds, tokens and time are bounded and
recorded. Stop on leakage, source/hash changes, oracle feedback entering admission,
unknown API accounting, budget exhaustion or invalid isolation. No paid launch
is enabled by the offline runner. All live success criteria, comparative tests
and failure-denominator rules are in the protocol.

## Decisions requested before further execution

1. Approve or revise the evidence scope: exact nominal work-time cards, missing
   mechanisms, and the stated H0–H4 identifiability family.
2. Keep D as an inquiry-efficiency control on this packet, or add a sparse-log
   block where a safe trial provides genuinely new identifying evidence.
3. Approve or revise the admission thresholds, three-attempt limit, four-question/
   two-trial budgets and synthetic charges.
4. Approve the proposed 48-lineage pilot design and $500 cap in principle.
   Paid launch requires a subsequent explicit go-ahead after isolation and the
   full five-job/direct-LLM/comparator adapters pass offline qualification.

## Reproduce without paid calls

```bash
python -m unittest tests.test_e8_packets tests.test_e8_admission tests.test_e8_evaluator -v
python -m studies.build_evidence_e8.qualify --packet results/e8/example-packet-003 --out results/e8/local-qualification
```

Use the repository environment with PythonPDEVS installed. The output directory
must be new; existing frozen evidence is never overwritten. Primary code hashes,
packet hash, thresholds, all diagnostic cases, gate receipts and fallback traces
are retained in the active qualification directory.
