# Blinded model adequacy and repair: protocol v1

Status: offline protocol and deterministic qualification infrastructure. No provider, live deployment, or private evaluation case is executed. Existing Depot-2 numerical sources remain unchanged. The question is whether an agent can recognize when its current model is inadequate for its decisions, investigate available evidence, propose a repair, and qualify it before reliance. Parameter adaptation, structural hazard revision, abstention, and retaining an adequate model are distinct outcomes. Prediction error alone does not establish a need to revise a decision model.

## Scope and future comparison

The queue calendar, vocabulary, seasonal structure and action set are supplied. Candidates change six scalar parameters, four seasonal multipliers, and a bounded hazard expression in `age_days`. The expression language permits constants, addition, multiplication, minimum, maximum and comparison. This is supplied representational capacity, not unrestricted model construction or general structure discovery. The adapter executes the native queue and calendar with a hazard substitution; it is not an independently implemented simulator.

The future comparison holds controller, action authority, qualification requirements and operating streams fixed. Its proposed operating controller is the guarded Planner128/H8. The eight-future, two-week comparison in this qualification gate is a bounded diagnostic, not that operating controller or evidence of its optimality.

| Future arm | Model maintenance |
|---|---|
| Frozen model | Initial evidence-fitted model retained |
| Scheduled linear refit | Conventional supplied-family estimation every eight weeks |
| Scheduled numerical rebuild | Training-only supplied step-plus-linear hazard fit every eight weeks |
| Bounded maintenance agent | Agent decides whether and when to investigate, repair, or abstain |
| Scheduled full rebuild agent | Agent reconstructs the permitted scalar-plus-AST model every eight weeks |

All proposals use the same gate and revision limit. The numerical structural control knows a useful generic basis; its success is not LLM discovery. Full rebuild means rebuilding within this bounded interface. Provider adapters and complete five-arm execution are **not implemented or authorized** by this freeze.

The future private schedule contains 32 paired operating seeds, each with stationary, scalar-parameter-change, and nonlinear-failure-law cases: 96 cases, 104 weeks each. Nonstationary onset is sampled independently between weeks 32 and 64. Parameter changes concern arrivals, productivity, or linear hazard rate. Nonlinear cases add a threshold-dependent hazard increment. Ranges and sampling are fixed in evaluator source; sampled values are private.

Public source reveals benchmark families and representational choices. Blinding is therefore limited to runtime-interface access to sampled assignment, onset, parameters and operating stream. There is no claim that a model trained on or reading the code is unaware of those families. Repository, filesystem or generic network tools would violate the agent access boundary.

## Capability boundary

`AdequacyBroker` receives recursively validated public state, delivered frames, current model and fixed settings. It never receives an evaluator `Case`, seed, onset, true law, schedule, hidden score or future outcome. Public records contain actual events and accrued costs. Allowlist conversion removes unknown evaluator fields; recursive closed schemas reject unexpected objects in scalar slots. The supplied job vocabulary is `PM`, `ordinary`, and `new`.

A future hosted agent receives a JSON packet and only two operations: request an already delivered public window, and submit a JSON proposal. A proposal includes intent (`continue`, `investigate`, `revise`, `fallback`), bounded reason, public evidence IDs and optional candidate data model. It contains no executable Python. `call_endpoint` passes JSON text only. It is an interface boundary, **not an OS sandbox for arbitrary Python callbacks**. Future provider integration must expose no generic file, shell, repository, network or evaluator tools and requires independent review.

Packets contain no change list, onset notification, candidate family menu, private seed or evaluator configuration. The current model and AST schema expose the necessary representation. The evaluator schedule is saved outside the repository; the public freeze contains only its canonical SHA-256 commitment and case counts. A private receipt binds it to the public source manifest. Hashes are provenance and integrity checks. The schedule remains unexecuted.

## Prequential lifecycle

1. **Identify or continue.** Examine delivered observations and the current model. Evaluator change is not an oracle alarm. Investigate, continue or fall back without forced repair. Record investigation counts and cost, including under stationarity.
2. **Investigate and propose.** Use only records available at the boundary. Hash and lock candidate plus construction prefix at week T. A replacement cancels the pending candidate and restarts validation. One candidate may be pending; at most 12 revisions per case.
3. **Observe under the incumbent.** Retain incumbent and operating authority for eight subsequent weeks. Before each outcome exists or is delivered, issue incumbent and candidate one-week forecasts from the same public state and authorized action. Diagnostic streams differ from operating streams. These observations are unavailable at candidate construction. Retrospectively dividing already seen records is prohibited.
4. **Qualify after delivery.** Test the locked candidate without refitting after eight records become public past evidence. Require 12 construction records. A changed hazard additionally needs 24 observable hazard trials and three failure events; a scalar-only candidate preserves the incumbent hazard and is judged by preissued aggregate forecasts. Candidate citations must be in its construction prefix. Inadequate exposure returns `INSUFFICIENT_EVIDENCE`, regardless of evaluator truth.
5. **Test prediction and semantics.** For a changed hazard, require mean hazard log-score improvement of at least 0.01 on newly delivered validation records. Reconstruct at-risk trials/failures from public event times, not hidden random marks. Check native-adapter time, work conservation, finite nonnegative cost, capacity, identity and ownership of unfinished in-flight work across guarded legal actions.
6. **Test decision relevance.** On the last two validation states, compare guarded legal-action rankings under incumbent and candidate models using eight common futures and two-week horizon. Require changed selected action and candidate-assessed margin above 1 cost unit. This is **model-relative action sensitivity**, not proof that the new action improves true cost. Improved prediction with unchanged ranking yields `DEFER_ACTION_IRRELEVANT`.
7. **Adopt, reject or fall back.** For a changed hazard, also require non-worsening preissued aggregate forecast discrepancy across arrivals, corrective arrivals, productive work, end-job count and cost. A scalar-only repair must improve that aggregate score by at least 0.01. Only then replace the broker model. Rejection retains incumbent. Fallback cancels pending repair and returns authorized `(48, 4)`. Evaluator measures subsequent operating value after actions execute, outside the adoption gate.

The aggregate forecast score is mean squared point-forecast error with fixed per-field divisors: 1 for counts and end-job count, 4 for productive work, and 10000 for cost. Candidate variance cannot lower it. Forecast variances are retained only as diagnostics. Gate thresholds and scaled forecast discrepancies are engineering precommitments, not calibrated probabilities or significance tests. Serial dependence, adaptive proposals and repeated attempts prohibit interpreting the log-score threshold as a hypothesis test. Policy-matched stationary calibration, complete computation accounting, operating-controller integration and a separately frozen analysis plan are required before efficacy testing. Any amendment gets a new version and source receipt.

The gate uses model-predicted costs for action sensitivity and realized **past** costs for forecasts issued before those costs existed. It never uses future operating costs, evaluator truth or oracle policy to approve repair. Predictions can be wrong yet decision-irrelevant; the guard can prevent informative exposure. Neither mandates revision or unsafe exploratory action. No safety authority is relaxed for identification.

## Evidence and accounting

The hash-linked event ledger binds evidence, proposals, locks, preissued forecasts, observations, qualification and adoption/retention. Tests check mutations and chronology. This is not an independent trusted timestamp service: the trusted local runner must call `before_action` before obtaining outcomes. Future deployment must preserve ordering in a separately supervised process.

Repair classification uses AST shape: numeric changes within a fixed expression are parameter repairs; changed expression shape is a structural proposal. This is a representation label, not proof of a different functional family; algebraically equivalent rewrites can change shape. Report separately: investigation/alarm rate, exposure availability, parameter-versus-structural proposals, predictive qualification, ranking sensitivity, adoption/rejection/fallback, operating cost, and net value after investigation/computation costs. Include failed proposals, diagnostic wall time, provider tokens, rollout cost and validation delay. This implementation records deterministic rollout counts and ledger events; it has no provider cost model. No-change cases measure false investigations and cost. Evaluator onset is only for retrospective delay analysis. Report identifiability rather than treating every undetected evaluator change as error.

## Executable deliverables and limitations

The package provides recursive contracts, constrained native hazard adapter, evidence-only numerical controls, prequential broker, JSON endpoint adapter, ledger, private schedule generator, source freeze and deterministic rehearsals. Tests exercise native equivalence, nested leakage, forbidden capabilities, chronology, null abstention and ledger integrity.

Rehearsals are public engineering examples. The stationary fixture uses the ordinary guarded world. The aged-PM challenge inserts 24 long-running preventive jobs and intentionally stale nominal hazard to provide exposure. It is not a naturally arising controller state or autonomous discovery. Both use a supplied numerical candidate, fixed `(48, 4)` actions, 12 construction weeks and eight newly delivered validation weeks. Retention is valid. Neither uses the private 96-case pool.

```bash
python -m unittest discover -s tests -p 'test_model_adequacy*.py'
python -m studies.model_adequacy.freeze \
  --out results/model-adequacy/protocol-v1 \
  --private-out /absolute/private/path/outside/repository/protocol-v1
python -m studies.model_adequacy.rehearsal \
  --freeze results/model-adequacy/protocol-v1/FREEZE.json \
  --out results/model-adequacy/rehearsal-v1
```

Output directories must be new. Rehearsal verifies source manifest before and after execution and retains complete public frames, numerical candidates, preissued forecasts and ledgers in compressed JSON. Open fixture evaluator descriptions remain outside agent packets. No claim of general self-modeling, efficacy, causal operating improvement or live readiness follows.
