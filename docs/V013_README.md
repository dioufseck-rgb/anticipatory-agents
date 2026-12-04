# Anticipatory Agents v0.13: navigation under uncertain causes

This release deepens the existing navigation domain. It tests environment-model correction, execution-model correction, stale prepared commands, and uncertainty that no available action can resolve. It preserves the original navigation implementation and shared core.

Start with `results/v013/navigation-v0.13-report.html` for an interactive trace viewer, `FINDINGS-v0.13.md` for interpretation, and `docs/V013_PROTOCOL.md` for the prospectively frozen study design. Raw controller submissions and received observations are in `runs/v013/`.

## What is implemented

- Six small fixtures, including an unchanged case, separate map/actuator changes, a combined change, a consequential stale route, and an enclosed start.
- Two public presentations: with or without the redundant `self_model` ownership display. Both keep explicit map/execution models, full public evidence, exact commands, plan dependencies, and identical operations.
- A prospective assessment envelope that records alternative explanations, admissible rotations, predicted final positions, evidence references, refuting observations, and diagnostic expectations before each action.
- A separate public-evidence evaluator that distinguishes an identified rotation from a lucky guess, and a supported map change from an unsupported assumption.
- A source freeze, retained invalid submissions, deterministic replay, and an observationally equivalent hidden twin for the enclosed-start condition.

The assessment envelope is study apparatus. It does not turn the native A* planner into a planner over multiple hypotheses. The unchanged native planner still uses one active map and one active rotation estimate.

## Run the checks

Python 3.10 or later is recommended. The simulator, frozen scorer, tests, and replay use the standard library.

```bash
python3 -m unittest discover -s tests -p 'test_navigation*.py'
python3 scripts/replay_navigation_v013.py --all
python3 -m studies.navigation_v013 verify
```

The prelive navigation suite passed 89 tests. Its retained output and the comparison with the V0.12 source archive are in `validation/v013-prelive.json`.

The portable replay wrapper checks the frozen controller instruction template against its original recorded absolute path bindings when a source bundle is relocated. It does not edit recordings or rewrite hashes. All behavioral replay comparisons and source identity checks remain mandatory. The frozen bridge can also be invoked directly in its original workspace using an absolute session path.

## Rebuild the report

Plotting uses Matplotlib and NumPy; the recorded environment used Matplotlib 3.10.8. The HTML report contains its data and needs no network connection.

```bash
python3 scripts/report_navigation_v013.py
python3 scripts/plot_navigation_v013_cases.py
```

This rebuilds views of recorded decisions. It generates no fresh controller inference. The renderer is postrun apparatus; the protocol, runtime wrapper, and public-evidence scorer were frozen before live decisions.

## Fresh controller operation

Each recorded live episode used a fresh ChatGPT subagent context. Every action was chosen by that LLM after reading the latest public packet. No policy script selected later actions. The exact controller instructions are retained in each session's `public/CONTROLLER.txt`, with raw envelopes in `responses/` and the accepted/rejected journal in `transcript/`.

The source exposes `studies.navigation_v013.start(session, condition, arm)` to initialize another session under the frozen fixtures. Use a new, opaque session directory beneath `runs/v013/`; retain its private condition mapping outside the controller context. Give a fresh external controller only its own public instructions and public files. Existing recordings must not be overwritten. The `step` command applies one externally supplied envelope; it is not an LLM client.

```bash
python3 -m studies.navigation_v013 step --session ABSOLUTE_SESSION_PATH --response NEW_RESPONSE_JSON
```

The action interface is a cooperative experimental access boundary in a shared workspace, not an operating-system sandbox. Token usage and pure model inference latency are not measured. A separately verified backend model-version identifier is not available.

## Source provenance

Base: the preserved Anticipatory Agents V0.12 archive with SHA-256
`6760984418abf26acbaf0c981b90d7508a3671e5ac3bb63e7357452019b54320`.

Ten shared/navigation files are byte-identical to that release. Their exact hashes, along with the new protocol, study code, and targeted tests, are recorded in `experiments/navigation_v013_freeze.json`. The release packaging manifest is separate from that prospective source freeze.

The compact bundle retains the expanded project source and recordings. Nested earlier release ZIP archives are omitted to avoid duplicating them. Replaying older studies that require their exact earlier archived source still requires that original release. All source and data required for the new V0.13 navigation checks and recorded replays are included.

The original V0.12 root README, findings, validation, and manifest are preserved in `docs/V012_*.md` and `docs/V012_*.json`. Current release validation is in `VALIDATION.json`; the current packaging inventory is `MANIFEST.json`. Those postrun documents are separate from the unchanged prospective study freeze.

## Interpretation

This is twelve pilot trajectories, one per condition and view. It is not a reliability estimate or an average treatment effect. The ownership-display comparison does not remove self/execution models, ordinary anticipation, the planner, or dependency information. A physical navigation failure can coexist with justified uncertainty; the trapped fixture was deliberately designed to expose that distinction.
