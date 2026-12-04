# Research roadmap after V0.5

## Completed scope

V0.3 supplied a finite self-reference architecture, grounded versioned model
revisions, prospective update predictions, and a small live diagnostic pilot.

V0.4 introduced real hourly demand and one virtual battery. The LLM authored
forecast formulas, selected analyses and models, and maintained a fallible
assessment of its model evidence. A common numerical planner executed decisions.

V0.5 keeps the physical system fixed and exposes a further part of the agent's
procedure: how it judges its models. Matched historical forecast and operating
scores are computed in both conditions; cost evidence is public in one and
withheld in the other. The agent can revise its declared evaluation criterion.
Six fresh contexts operate the previously reserved week. Conventional selectors
compare the same six candidates under MAE and operating-cost ranking. Completed
outcomes and their limitations belong in `FINDINGS.md` and the generated report.

## Next questions

1. **Test the evaluation procedure across environments.** Prespecify multiple
   additional series and periods before inspecting outcomes. Replicate fresh
   controllers within each condition, and treat distinct series or periods as
   environment replications. The current six runs share one demand week.
2. **Test whether declared criteria guide decisions.** Compare stated metrics,
   cited evidence, actual candidate choices, and subsequent consequences. A
   `supported` record currently means that the agent made a claim with existing
   citations; the runtime does not establish the claim's validity.
3. **Let the agent propose a bounded change to its evaluator.** Candidate changes
   could concern historical window length, peak weighting, or inventory
   valuation. Keep a separate prospective scoring rule and an untouched future
   period, so changing the evaluation procedure cannot redefine success.
4. **Make plan dependencies operational.** Let plans persist across model
   revisions and require explicit decisions about invalidation. Current runtime
   behavior always regenerates a plan from the selected model.
5. **Measure the value and cost of investigation.** Vary diagnostic information
   and budgets while recording actual planner work, provider usage, and timing.
   Symbolic analysis units and simulated energy costs do not measure LLM cost.
6. **Broaden model construction when needed.** Add a few structurally richer or
   fitted predictors while preserving artifact identities, chronological data
   access, and clear separation of historical selection from prospective tests.

The current self-index describes ownership and dependencies; its evaluation
criterion is a revisable record, not a rewritten evaluator algorithm. Recursive
improvement of the model-building machinery remains a further research question.
No release establishes subjective consciousness or changes to the underlying
LLM's weights.

Keep the energy system small until a cognitive question needs a new mechanism.
Weather, solar generation, equipment faults, markets, and many-site coordination
can wait. The present architecture already supports consequential errors,
uncertain forecasts, model correction, and scrutiny of the procedure used to
judge those models.
