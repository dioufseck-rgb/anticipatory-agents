# ED1 calibration and development scope

24 December 2026. Calibration and the frozen twelve-case development run completed. This is not preregistered confirmation.

The first attempt failed on selector JSON-mode input validation; the corrected
fresh case completed all three arms. See [calibration 001](../../results/ed1/live/calibration-001/REPORT.md),
[calibration 002](../../results/ed1/live/calibration-002/REPORT.md), the [development report](../../results/ed1/live/development-001/REPORT.md), and the
[development freeze](../../results/ed1/live/development_freeze.json). The table
below retains the original first-calibration specification for provenance.

Purpose: establish that the real OpenAI path supports the frozen call contract
and that the agent can request, interpret and stop model experiments during
sequential operation. One case cannot establish comparative performance.

| Setting | Proposed value |
|---|---|
| Case | One five-job workshop, generator seed 6400000 |
| Actual-world stream | 8400100, independent of planning |
| Planning stream | 9500100, shared across arms at matching snapshots |
| Arms | D direct; F fixed experiments; A bounded experiment designer |
| Model | gpt-5.4-2026-03-05, low reasoning for designer and selector |
| Output caps | 2048 designer; 4096 selector |
| Investigation limit | Three designer calls; 512 model transitions per decision |
| F sampling | Eight replications per legal root, balanced allocation, completion horizon |
| Norm | Total weighted tardiness; first-inspection failure probability 0.3 |
| World clock | Pauses during deliberation; report deliberation separately |
| Spending ceiling | USD 10 for all calibration runs; USD 40 separately for development; USD 50 combined |
| Key and prices | Runtime credential supplied; standard model prices verified on 24 December 2026 |

The user's approval covers the first two stages only. See
[`approved_stages.json`](approved_stages.json) for the scope and accounting rules,
and [`prices_2026-12-24.json`](prices_2026-12-24.json) for the verified quote.
No confirmation or robustness runs are authorized. A new run directory does
not reset a stage budget. Deduct earlier spend and unresolved reservations
before assigning the remaining ceiling to another run.

Before POST: confirm the exact model, background/stored-response support,
quote provenance, output/work/input caps, request recovery, and the authorized
ceiling. No automatic model/provider substitution. The first actual request
itself is part of calibration; offline adapter tests do not establish server
compatibility.

Use a new output directory, the recorded price quote and the approved ceiling:

```text
python -m studies.experiment_design_ed1.run
  --out runs/ed1/live-calibration-001 --live
  --cases 1 --case-seed 6400000 --world-seed 8400100 --planning-seed 9500100
  --max-usd 10 --prices studies/experiment_design_ed1/prices_2026-12-24.json
```

The line breaks above are explanatory; run as one shell command (or use that
shell's continuation syntax). Windows users can substitute the virtual
environment's `Scripts\python.exe`. No Docker is needed.

Inspect every A request: alternatives, scenario conditions/probability, horizon,
replications, remaining commitments, rejection feedback and stopping. Inspect
the common selector's received evidence and chosen action, without using private
reasoning traces. Record whether incomplete or conditional results were treated
as unconditional total-cost evidence. Do not reward a conditional ranking flip
merely because it exists.

Save requests/responses, visible output, states, actual observations, decisions,
model work, native calls, all reported usage, reservations, latency and failures.
Run the separate evaluator only after execution. Distinguish optimal-continuation
regret, fixed-rule rollout costs and realized operational cost.

Stop a failed episode without rephrasing/retrying its failed generation. Continue
unrelated assignments only after known terminal failures. Pending response IDs
are retrieved; uncertain submissions pause the entire run for reconciliation.
Reaching a ceiling pauses the run without silently creating a new budget.

After calibration, change prompts or limits only in a new version/run directory.
Review calibration and freeze source/prompts before the authorized twelve-case
development run. Its planned fresh generator seeds are 6500000-6500011, world
streams 8500000-8500011 and planning streams 9600000-9600011. Select a separate
confirmation set only if that subsequent stage is authorized. Model
building, structural repair and charging deliberation to the operational clock
remain separate studies.
