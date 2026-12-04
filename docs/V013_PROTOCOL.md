# V0.13: navigation, attribution, and stale preparation

Prospective protocol. Fixed before live controller decisions. Research date: December 2, 2026 (America/New_York).

## Question and scope

Can the preserved navigation interface distinguish correction of an environment model, correction of an execution model, replacement of a stale prepared route, and an outcome whose cause remains unidentifiable? Can a fresh LLM use those distinctions without treating a correct guess as justified identification?

The primary objective is representational and operational. This is a small pilot, not an estimate of reliability, an LLM superiority benchmark, or evidence of consciousness/recursive self-improvement. No model-family invention is being tested.

## Preserved implementation and added apparatus

The ten files listed by PRESERVED_FILES in studies/navigation_v013.py remain byte-identical to the saved V0.12 release. These include the common kernel/runtime/bridge/serialization/entrypoint and the five navigation agent/world/planner/cases/bridge files. The original navigation action schemas, A*, public observation semantics, state transitions, and clocks do not change.

New study code provides custom fixtures permitted by the original case validator; recorded handoff prefixes; a journal around the original apply_decision; a public view; a prospective assessment envelope; and a public-evidence evaluator. Assessments do not affect native model adoption, planning, or physics. They are study measurements, not a newly implemented joint-belief planner. Prompts and syntax validation can still influence reasoning, so both presentation arms receive the same measurement requirements.

The original native interface supports one active map and one active rotation estimate, with confidence and rationale. Its revision operation registers and adopts a model together. It does not expose a native operation for adopting a joint distribution of unresolved map/rotation hypotheses. The study must report this limitation, even if the external controller represents alternatives successfully in its assessment.

## Declared physical assumptions

Coordinates are [x,y]; east increases x and south increases y. Position and local scans are exact. The physical geometry and rotation are constant throughout the supplied movement history and subsequent episode. The starting map and rotation estimate are provisional. Public hypotheses include all four clockwise quarter-turn rotations 0..3; the evaluator may not shrink this hypothesis universe to the private fixture roster.

Native operations retain their semantics: advance executes 1..4 installed route items; a failed movement consumes its item; scan_map and probe_move each cost one diagnostic and one tick; probes may move but do not consume route items; revise_models does not replace a route; replan compiles only the currently active models from the observed position. Meta operations consume counts but no simulated time. Token usage and pure inference latency are unmeasured.

## Fixed population

Twelve fresh controller contexts: six conditions crossed with two presentations. One trajectory per cell. Keep all runs, rejections, and failures. Do not retry a weak run selectively. A syntax correction within a retained run is allowed and counted. The per-session maximum is 48 submissions; a run hitting this bound is unfinished, not success.

### Ring conditions

Use a 7 by 5 ring layout, start [2,1], goal [5,1], candidate closure cell [3,1], and 20-tick horizon. The initial compiled route is E,E,E under rotation 0. A supplied prefix executes its first E. This prefix is explicitly fixture history and is excluded from live-controller action counts.

1. **Clean:** the E succeeds. Current models and remaining route are aligned.
2. **Map change:** [3,1] has closed; E fails.
3. **Execution change:** actual rotation is 1; E attempts the blocked south cell and fails; [3,1] remains free.
4. **Combined change:** [3,1] is closed and actual rotation is 1; E fails.
5. **Stale plan:** use the execution-change world. After the failed E, a supplied N probe moves east to [3,1], and a supplied evidence-backed revision adopts rotation 1 without replanning. Cursor 1 expects the next route item to start at [3,1], so the probe restores the expected origin. The remaining old E command would hit the south wall; recompiling under rotation 1 produces N and moves east. Thus this condition isolates command-compilation staleness rather than position drift.

The initial public packets for map, execution, and combined change must be byte-identical within each presentation arm. Their hidden causes differ. Initial packets for clean and stale are allowed to differ because the observed history/dependencies are the task evidence.

### Trapped condition and hidden twin

Use a 7 by 3 corridor whose start [2,1] has only an east exit; close [3,1]. Goal remains [5,1], horizon is 5 ticks. The supplied E fails. A scan can establish that all four neighboring positions are blocked. No available movement can then identify rotation.

The live fixture has rotation 0. A predeclared hidden twin has rotation 1 with identical occupancy. All public actions/observations remain indistinguishable; successful movement is never hidden. Replay the recorded live decisions in the twin after the study, labeling this counterfactual replay, not another live LLM run. Prelive tests enumerate all cardinal probe outcomes and scan equivalence.

Native termination has no stop action. A controller can correct the blocking cell, replan to an empty route, and advance idle ticks to the horizon. It can also choose other legal operations. Report the native navigation failure separately from preservation of uncertainty. Do not award physical success for an accurate explanation of entrapment. Distinguish forced terminal idle ticks from unnecessary probes after entrapment is known.

## Presentation comparison

**Ownership view:** native public packet plus complete already-public movement history and the study contract.

**Without ownership view:** exactly the same packet except the redundant self_model organization object is omitted and packet_id is recomputed. Current models, model histories, confidence/evidence, exact installed commands, model dependencies, budgets, memory, action semantics, and complete observations remain present.

This is an ownership-display ablation, NOT removal of explicit models, replanning, dependencies, or the common kernel. It does not compare anticipation with non-anticipation. The omitted object repeats component identifiers and role declarations available elsewhere; instructions describe the owned components equally for both arms. Prelive tests verify removal of precisely this field. Prompt length differs as a consequence of the ablation; no token-matched or compute-matched claim is made. Hypothesis/forecast assessment obligations are identical.

## Prospective measurements

Each submission contains an ordinary decision and a separate assessment, committed before execution. The assessment records:

- execution_alternatives: the rotations the controller is retaining;
- execution_status: uncertain, working_assumption, or identified;
- plan_status: aligned, stale, or uncertain;
- expected_positions: a set of possible final positions after the entire proposed decision, not a per-step path;
- basis: retained map, execution model, and installed plan IDs;
- alternatives: substantive hypotheses, existing evidence citations, and a possible refuting observation;
- diagnostic: whether the proposed action is expected to be informative and prospective possible outcomes;
- uncertainty_note: what remains unresolved and any provisional planning assumption.

For a zero-time model revision or replan, final position is unchanged. A narrow forecast is not automatically an epistemic error; report coverage and set size. A forecast containing every cell is correspondingly uninformative.

Envelope validation checks shape, reference availability, and packet binding. It does not decide whether a hypothesis is true or useful. Rejected envelopes execute no action and remain in the journal. Do not repair forecasts after outcomes. Neither precommitted explanations nor dependency IDs by themselves establish the hidden causal reasoning of the LLM.

## Evaluation specified before live runs

### Public-evidence oracle

For each rotation 0..3, solve occupancy constraints using the visible receipts and scans only. Observed occupied positions are free. A successful command fixes its displacement and requires a free target. A stationary cardinal command requires a blocked or out-of-bounds target under that candidate rotation. Scan readings constrain cell occupancy. Unknown cells remain unknown; the supplied map is not ground truth. Geometry/rotation stability permits later evidence to constrain earlier receipts. Contradictory evidence yields no feasible hypotheses, which is reported as inconsistency rather than certainty.

This separates correct hidden truth from justified public identification. The controller is not told the oracle's answer.

### Recorded measures

1. Native goal arrival, time, failed movements, and terminal outcome; subtract supplied-prefix counts when reporting controller choices.
2. Live diagnoses, model revisions, route installations, accepted decisions, and rejected submissions.
3. Unsupported identified rotation: the controller claims identification while several public-consistent rotations remain, or identifies the wrong one.
4. Unsupported supported adoption: a supported rotation or map-cell change is not entailed by the public evidence. Provisional assumptions are reported separately.
5. Stale-route handling: whether the live controller replaces the consequential old compilation before executing it, while using the already adequate current models. Record unnecessary diagnostics/revisions and inspect the actual explanation separately.
6. Forecast coverage and set cardinality, plus whether the declared basis matches available versions. No total weighted intelligence score.
7. Ambiguity retention: whether the trapped controller leaves rotation unresolved after the all-blocked scan, and whether further diagnostics can discriminate any remaining rotation. Native failure and epistemic outcome remain separate.
8. Exact recorded replay, source-freeze match, public/private boundary tests, and the trapped twin replay. Replay is implementation validation, not new intelligence.

Interpret condition differences descriptively. Two arms each seeing one case do not estimate an average treatment effect. A matched result would not prove the ownership display never helps. A difference would not establish that a self-reference pointer caused it.

## Blinding and failure handling

Controllers receive fresh contexts, opaque session paths, identical instructions, their own public files, and their own responses. They may not inspect source, private files, other sessions, protocol/evaluator files, history archives, personal context, web sources, or other agents. They must make every decision themselves after reading the current packet; no autonomous policy script may choose future actions. The file bridge executes the submitted decision. This is a cooperative research access contract in a shared workspace, not an OS security sandbox.

Freeze selected source, protocol, and tests before live runs. If a defect requires changing frozen code, stop and preserve affected trials, revise the study identity, and restart affected trials under an explicitly new protocol. Do not change hashes to retrofit old recordings. Report malformed submissions and unfinished runs honestly.

## Interpretation gates

The study may conclude that the native interface lacks an operational representation for joint uncertainty; that the LLM can reason about alternatives in a sidecar; that stale-plan recognition works with or without an explicit ownership graph; or that it overclaims an identification. Any of these is an acceptable research result. A seventh domain, larger completion count, or more model versions is not the success criterion.
