# V0.6 pre-live audit

## Disposition

**Final audit disposition: cleared for the predeclared runtime freeze and prospective pilot.** The initial freeze blocker A1 and reporting issue A2 were fixed by the implementation owner and independently verified on synthetic data before release. No unresolved runtime blocker or public information leak was found in the audited paths. Findings A3–A7 remain interpretation limits, not grounds for changing the task after outcomes are seen.

This audit inspected source and ran **synthetic data only**. It did not load the real facility trace, inspect the prospective values at `[1008:1032]`, run real episodes, inspect live controller outcomes, or modify runtime code. The independent reproduction scripts constructed their own 528-hour series at an origin of 504. Runtime fixes belong to the implementation owner; any fix verification is recorded separately below.

## Scope and evidence

Primary review covered `facility_agent.py`, `facility_world.py`, `facility_planner.py`, `facility_bridge.py`, `design_v06.json`, and `docs/FACILITY_CONTROLLER_PROTOCOL.txt`. Supporting review covered the formula evaluator, the facility data-loader source, declared controls in `facility_experiments.py`, and evaluator-only local branches in `experiment_facility.py`.

The following targeted suites were executed independently, without the real-data test module:

| Suite | Tests | Result |
|---|---:|---|
| `test_facility_world.py` | 19 | Passed |
| `test_facility_planner.py` | 18 | Passed |
| `test_facility_agent.py` | 9 | Passed |
| `test_facility_bridge.py` | 3 | Passed, including added recovery regression |
| `test_facility_experiments.py` | 13 | Passed |
| `test_experiment_facility.py` | 3 | Passed, including added superseded-revision regression |
| **Total** | **65** | **Passed** |

Each was run with `python3 -m unittest discover -s tests -p '<suite>' -q`. Additional independent synthetic probes reproduced A1, the reverted-revision metadata in A2, and exact schedule equivalence in A3. The bridge and local-evaluator suites were rerun after their added regression tests and fixes; the 65-test total counts distinct tests across these targeted executions. A separate post-fix bridge probe also verified recovery from a conditional division-by-zero formula through episode completion and exact replay. The implementation owner's broader suite result is separate from this audit's independently executed count.

## Ranked findings

### A1 — High, resolved before freeze: a fallible formula could make the interface unrecoverable

**Locations:** `facility_agent.packet`, `_world_model`, `apply_decision`; `facility_bridge.step` and `_publish`.

Model admission evaluates the proposed formula on the history currently available. This cannot guarantee that the same formula remains numerically valid after subsequent observations change its features. `packet` evaluates the active formula without a recovery path, and `apply_decision` calls `packet` before examining any requested corrective revision.

The independent reproduction used 504 historical hours at demand `0.5`, followed by synthetic demand `1.0`:

1. Create a state at origin 504.
2. Submit `revise_models` with `world_expression="20 * trend"`, provisional confidence, and no evidence citations. It is accepted; the current forecast is exactly `20.0`.
3. Submit `advance` for one hour. The physical transition is accepted and the clock becomes 1.
4. Call `packet`. It raises `ValueError: Every demand forecast must lie in [0, 20] kWh` because the newly observed rise changes `trend`.
5. Try to submit a corrective revision to `mean7`. `apply_decision` raises the same exception before it can inspect the correction.

The bridge persists `private/state.json` before generating the next public packet. Consequently this failure can leave committed private progress and stale public files, rather than merely reject a bad proposal. A division-by-zero conditional whose selected branch changes with later observations has the same structural risk.

**Required fix:** make current-model forecast failure a representable public state. Return a stable packet with a null/unavailable current forecast and an explicit model-evaluation error/status. Preserve the active model, evidence, installed plan, accepted commands, and elapsed observations. Permit an explicit corrective model revision, continued execution of the installed schedule, and paid inspection. An attempted `replan` under a currently invalid formula can reject atomically with the public error. Do not silently clamp the formula, substitute a preferred predictor, auto-repair the plan, or roll back a legitimately elapsed physical hour.

Add a synthetic end-to-end regression that admits a currently valid formula, observes its failure after time advances, verifies publication of the new clock, corrects the formula, replans explicitly, and verifies exact recorded bridge replay. A division-by-zero case should also remain recoverable. Check that a previously registered model is evaluated when reactivated, or is at least represented as invalid without making the packet unavailable.

### A2 — Medium, resolved before freeze: the next replan is not necessarily a repair of a revision

**Location:** evaluator-only `summary(..., evaluator=True)["model_revision_plan_repair"]`.

For every semantic model revision, the current code finds the next event whose action is `replan`. It does not verify that the installed plan uses the model IDs produced by the revision. An independent synthetic sequence `delay 0 → 1 → 0 → replan` produced timing records for both revisions even though the installed plan assumed delay 0.

The individual fields accurately describe the time until the next replan. The enclosing name can invite a stronger interpretation than those fields establish.

**Exact reporting fix:** either rename/document this collection as revision-to-next-replan timing, or add dependency-matched fields. For the latter, inspect the first subsequent installed plan's dependencies, compare each changed model dimension against the revision's resulting model ID, and record whether that revision was incorporated, superseded, or never followed by a plan. A superseding/reverting revision must not be credited as repaired merely because a later replan exists. If two model dimensions changed separately, report their incorporation separately rather than giving both blanket credit.

The local-branch evaluator already uses installed-plan dependencies to select meaningful branches, so this caveat does not invalidate its physical comparisons.

### A3 — Medium, identification: an inspected pending pulse can make delay-model changes redundant

**Locations:** `expected_pipeline`, planner `_pipeline`, and local prior-model branches.

The expected pipeline legitimately includes a currently inspected pending acceptance, even if the active delay belief would otherwise place it in the past. FIFO then permits at most one pulse per hour. A binding pulse at the next execution slot pushes every newly issued pulse back by one slot.

An independent synthetic delay episode advanced to hour 8 and inspected execution, returning at hour 9 with one pending pulse. Calling `plan_facility` with that same public state, forecast, and pending pulse under delay 0 versus delay 1 produced **identical issue schedules and identical predicted physical outcomes**.

This is correct queue handling, not an information leak. It means an immediate benefit from inspection plus replanning cannot automatically be attributed to the changed numerical delay declaration. The inspection and FIFO rule may already provide all information needed for the next plan. A maintained delay belief can still matter at later replans when the inspection is no longer contemporaneous.

**Required interpretation:** distinguish the effects of acquiring execution evidence, explicitly rebuilding a plan, and changing the delay model. Retain the same inspection evidence in the old-model counterfactual, as the current evaluator does. Report equality of schedules/outcomes when found, and do not force a positive model-revision explanation for a tie.

### A4 — Medium, comparison scope: control resources are unequal

The hourly fixed and receipt/residual controls can rebuild schedules at every hour; the live LLM has eight total installations including the common initial plan. The rules also have larger model-revision budgets. The execution-state reference receives the current true delay and queue without diagnostic cost. These distinctions are declared in code and are useful reference comparisons, but they are not compute- or information-matched interventions.

The fixed four-hour control also notices job C at its next decision boundary, hour 12, whereas an hourly controller can act at release hour 10. A difference from that control can result from observation/replanning cadence. Inclusion of the fixed hourly control helps expose this effect.

**Required interpretation:** show each control separately with its planning, revision, and diagnostic counts. Label the state-aware reference's additional information and the hindsight run's future access. A live win or loss against the best causal control is a comparison of complete operating procedures, not isolated evidence for the self-model representation.

### A5 — Medium, causal scope: local branches estimate fixed-interval plan effects

`local_plan_branches` copies the factual state immediately before a replan whose active model IDs differ from the installed plan's dependencies. It compares the factual replacement, retaining that installed plan, and rebuilding at the same observed state with the installed plan's prior model IDs. It stops at the next factual replan or episode end.

The branch rollout holds physical start state, already accepted commands, future demand/intervention sequence, and elapsed interval fixed. Not replaying intervening model revisions or diagnostics is physically valid here because those actions do not replace the installed plan and diagnostics advance time under that plan. The factual branch matched the original physical metrics in the synthetic evaluator test.

This estimates a local plan effect over a **factual-policy-selected interval**. It does not regenerate what the LLM would do after counterfactual observations, estimate a whole adaptive-policy effect, or isolate which of several simultaneous model changes mattered. The prior-model comparator means the models used by the previously installed plan, which need not be the immediately preceding model revision if several revisions occurred before replanning.

**Required freeze language:** define this selection and comparator exactly as implemented. Exclude zero-hour branches from substantive counts, as the aggregation currently does. Do not interpret multiple branches from one day as independent experiments.

### A6 — Medium, generalization: one exogenous day and a deliberately small intervention family

The six fresh controller contexts are two reasoning trajectories for each of three interventions on the same 24-hour demand path. They provide no independent-day replication. The environment changes by one permanent additive demand step or one persistent adapter-delay step; the delay hypothesis class is already limited to 0 or 1. Ordinary observations expose actual background demand separately from jobs and battery effects.

These choices make the mechanisms inspectable and make different error sources distinguishable. They also limit claims about general diagnosis under hidden or interacting real-world disturbances. The source time series is real; the facility, battery, jobs, queue intervention, and additive demand intervention remain simulated.

**Required interpretation:** report this as a prospective, structured pilot on one source day, with explicit synthetic interventions. No significance claims or population generalization follow from six contexts. The supplied self-index and ownership organization are not themselves randomized or ablated, and the experiment cannot establish the causal value of self-reference or conscious experience.

### A7 — Low, design wording: six device-hours of total slack is not six deadline-hours of slack

The frozen jobs require 18 kWh on a 1 kW resource over a 24-hour episode, which leaves six nominal service-hours by episode end. All jobs are due by hour 22, so the aggregate service-only slack for meeting every deadline is four hours, before considering release windows, the hard grid limit, background demand, or battery losses.

Ignoring the feeder/background constraints, the release/deadline workload is feasible: cumulative work is 5 by hour 8, 11 by hour 14, and 18 by hour 22. This does not establish feasibility on the unseen real day.

**Reporting clarification:** keep the predeclared job sizes and limits. Describe six hours as episode-wide device capacity slack and assess actual physical feasibility with the labeled hindsight relaxation after the freeze. Do not retune task difficulty after seeing the held-out outcome.

## Boundaries and accounting that passed review

- **Temporal data boundary:** `history` uses only the initial prefix plus elapsed physical background observations. Forecast features and validation folds use strict prefixes. The source loader's normalization contract uses only the first 168 source observations; no future-derived scale was found in the loader source.
- **Scenario separation:** public packets, histories, public summaries, and plan outputs match across clean/demand/delay cases before the change executes. Public payloads omit scenario identity, change timing, true adapter state, ready times, and private prediction correctness.
- **Future jobs:** public state and ordinary planner input include released jobs only. The originally installed plan remains unchanged when a new job arrives. Only the explicitly noncausal physical relaxation receives future jobs at the start.
- **Diagnostic timing:** historical model analysis records the history cutoff before paying its one-hour time cost. Execution inspection runs the installed plan for one hour and then returns receipts and pending acceptances. Both consume a diagnostic unit. Paid evidence persists in the public episode history.
- **Queue information:** ordinary planning uses owned execution beliefs, publicly issued commands, and inspected records. Mutating the private queue or unseen future values did not change the public packet or ordinary planner call inputs. Accepted commands retain fixed readiness and FIFO order; replacements affect unsent pulses only.
- **Persistent plans:** semantic belief changes preserve the installed plan and actual queue. Explicit replanning updates dependency IDs and retains the binding pending prefix. There is no automatic public stale/correct label that gives the controller a hidden evaluator answer.
- **Physical execution:** hard feeder capacity, battery power/charge limits, nonexport, background-first service, per-job limits, and the shared service resource are enforced by the world. Independent planned-command replay checks LP/dispatcher consistency.
- **Deadline and late-work accounting:** deadlines snapshot remaining work after interval `deadline - 1`. Later completion cannot erase that deficit. Late backlog accumulates separately and final unfinished work remains explicit. All mandatory job work remains accounted for; no admission decline was found.
- **Economic accounting:** cost components add to gross cost; the terminal adjustment is `gross_cost - 0.171 * (final_soc - initial_soc)`. There is no hard terminal inventory target. Score comparisons preserve service priorities before energy cost with a declared `1e-6` comparison tolerance.
- **Prospective predictions:** predictions bind to a command/job before the elapsed interval. Public records contain submitted predictions but not private correctness flags. A pulse still undelivered at episode end remains unresolved rather than falsely correct.
- **Bridge and protocol:** duplicate JSON keys, nonfinite JSON constants, stale packet IDs, and invalid schemas reject without accepted physical progress. Recorded replay checks requests, responses, decisions, results, public projections, and private final state. The controller protocol explicitly limits source access and numerical fitting to the public interface; it correctly calls this a protocol restriction rather than a filesystem sandbox.

## Minimum freeze requirements

1. Resolve A1 and verify recoverable publication, explicit correction, retained plans/queued commands, and replay on synthetic data. **Completed; see addendum.**
2. Record A2's meaning or add dependency-matched reporting before interpreting revision-to-plan repair. **Dependency-matched reporting completed; see addendum.** Freeze the precise local-branch definition and the inspection/FIFO caveat in A3.
3. Freeze source, design, controller protocol/assignments, trace identity, scenario/session mapping, and scoring/comparison rules before any prospective outcome is inspected. Include the runtime formula-evaluator dependency and evaluator/controls in the source manifest.
4. Run fresh controller contexts with only their assigned public surfaces. Preserve every accepted/rejected submission and exact replay artifacts. Keep private evaluation and causal-control results out of controller contexts.
5. Preserve the declared job sizes, intervention parameters, model grammar, diagnostic cost, score priorities, and prospective window regardless of the first outcomes. Any later design change belongs to a separately versioned experiment.

## Fix verification addendum

**A1 verified resolved.** `packet` now catches current-formula `ValueError`, publishes `current_world_forecast_kwh: null` with `current_world_forecast_status: {valid: false, error: ...}`, and preserves the active model and installed plan. Valid forecasts publish an explicit valid status. The status concerns a computation from already public observations; it is not a hidden world-model correctness certificate.

The added `test_forecast_failure_after_observation_is_recoverable_and_replays_exactly` passed in the three-test bridge suite. It covers the original `20 * trend` failure, coherent publication after elapsed time, rejection of an invalid replan, explicit formula correction, and recorded replay.

An independent post-fix end-to-end bridge probe used `0.5 if trend <= 1 else 1 / 0`, which is valid on stationary synthetic history and raises division-by-zero after the next synthetic rise. It verified all of the following: the new hour was public; the forecast was null with the exact computational error; the installed plan remained unchanged; replay matched while the formula was invalid; replanning rejected; another hour could execute under the installed plan; explicit revision to `mean7` restored a valid forecast without changing the plan; explicit replanning then succeeded; and the completed 24-hour transcript replayed exactly.

**A2 verified resolved.** Evaluator timing records now add `following_plan_model_matches_revision` for each changed model dimension, `revision_dependencies_installed`, and `timing_metadata_only: true`. The added superseded-revision regression passed: the delay-1 revision in `0 → 1 → 0 → replan` is not marked incorporated, while the reverted delay-0 model is. These fields establish dependency matching, not that the plan improved outcomes.

The audit did not change runtime, tests, real trace values, controller sessions, or scoring rules. Its only repository modification was this audit document. The verified fixes occurred before the freeze and before this auditor inspected any prospective outcomes.
