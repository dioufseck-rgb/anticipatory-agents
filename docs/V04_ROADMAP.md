# Research roadmap after V0.4

## Completed scope

V0.3 supplied a finite self-reference architecture, grounded versioned model
revisions, prospective update predictions, and a small live diagnostic pilot.
Its exact source archive and evidence remain preserved.

V0.4 moves to real demand and a small consequential control task: one fixed
hourly trace, one virtual battery, authored forecast formulas, common numerical
planning, persistent fallible evidence assessments, and a four-cell live pilot.
The pilot covers seven days after 21 days of history. Numerical comparisons
also cover fourteen days. Full results belong in the generated findings.

## Next questions, selected by evidence

1. **Replicate the representation comparison.** Run multiple fresh controllers
   per condition over prespecified additional series and periods. Keep models,
   data access, budgets, and scoring comparable. Measure variation before
   attributing a difference to the self-model.
2. **Make plan dependencies operational.** Let plans persist across decisions
   and model revisions. Require the agent to decide which plans to invalidate;
   current plans are always rebuilt by the shared runtime.
3. **Measure the value of inspection.** Offer targeted internal diagnostics whose
   information and computational costs differ. Compare useful correction with
   unnecessary analysis, including accurate-confidence cases where no change
   is needed.
4. **Align learning with control.** Compare MAE-driven selection with validation
   that scores consequential peaks and operating outcomes. Prevent validation
   from seeing its future and distinguish forecast quality from policy quality.
5. **Broaden model building carefully.** Add a small number of fitted or
   structurally richer predictors while preserving transparent provenance and
   chronological validation. The current feature vocabulary is supplied.
6. **Measure actual inference costs.** Use a provider interface exposing usage
   and timing. Keep real usage separate from the current symbolic analysis
   units and experimental operating-cost units.

Keep the physical system small until the cognitive questions require a new
mechanism. Weather, solar, market interaction, equipment faults, and many-site
coordination are optional later extensions, not prerequisites for this study.

Recursive improvement of the model-building algorithm remains a later question.
Neither the supplied self-reference graph nor successful corrections establish
subjective consciousness or general self-awareness.
