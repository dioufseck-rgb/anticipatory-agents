# Proposed first live ED1 calibration

24 December 2026. Ready for review; **not executed and not preregistered**.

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
| Spending ceiling | Awaiting a new ED1 authorization; never borrow the completed Use-pilot budget |
| Key and prices | Private environment key and current matching model quote required |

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
  --max-usd <approved-ceiling> --prices <verified-quote.json>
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
Select a separate development/evaluation set before interpreting results. Model
building, structural repair and charging deliberation to the operational clock
remain separate studies.
