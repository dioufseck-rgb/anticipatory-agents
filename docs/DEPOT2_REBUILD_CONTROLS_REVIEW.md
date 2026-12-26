# Independent source review: reconstructed Depot-2 controls

26 December 2026. Review of `planner.py`, `baselines.py`, `experiment.py`, the planner protocol and related interfaces. No paid calls or new research simulations were made for this review. The reviewer implemented the world and independent event simulator, so this is a separate-workstream review of the controls, not an independent endorsement of the reviewer's world implementation or an external audit.

## Finding and scope

No blocking source-level information-boundary or tuning-accounting defect was found. The study is explicitly a reconstruction with new assumptions and seeds. Its results must not be presented as exact reproduction of the lost Depot-2 implementation.

This review checks implementation and available preparation receipts. It does not claim to have independently reproduced the final development, evaluation or diagnostic outcomes. Numerical source files were not edited during the frozen experiment.

## Evidence boundary

Only the arm designated `correct` receives the evaluator's current law. The law remains fixed within each forecast and supplies neither future change timing nor realized future marks. Correct-current results are therefore privileged model diagnostics, not evidence-equal agent results.

Ordinary policies receive the public snapshot and no hidden law argument. Conventional estimation reads observed arrival counts, work requirements, productive work, busy hours, incident counts and the explicitly supplied exposure statistic. New-category work is estimated from visible records; an unseen category receives the observed ordinary-work mean rather than the true ten-unit value. Model-tuning accepts a fitted model and synthetic seeds, not real-trial candidate costs or the winning real-trial coefficients.

The estimator is not structure-free: four-phase seasonality, the scaled three-point work family, calendar/dispatch logic and linear age-hazard form are supplied. The exposure statistic itself uses that conventional structure. Re-estimation cannot discover the threshold hazard by changing its functional form. The reports must retain this advantage and misspecification.

The unfamiliar-type check uses public category labels. It can report the first new label immediately upon delivery of the corresponding weekly record, but it does not identify an unlabelled mechanism or know the new category's population frequency from one arrival. The first repair fits a short recent record window, so detection at the first record does not imply an immediately adequate parameter estimate.

## Tuning and freeze

The complete 30-setting development matrix crosses the requested future counts, horizons and continuations. Settings use nested common forecast-seed prefixes. The selected setting minimizes development accrued cost, with deterministic compute/order tie-breaking; no final evaluation cost enters the selection. Source hashes and the full matrix are written before development and checked afterwards.

The separate pools are history 51000–51003, hidden-world trial tuning 52000–52001, development 53000–53003, initial model tuning 54000–54001, subsequent model tuning 55000–55001, and fresh evaluation 56000–56007. Forecast seeds begin at 930000; additional same-state experiments begin at 960000. The same seeds are paired across conditions, so condition branches are not independent operating histories. Intervals within each condition resample seeds, not weekly decisions.

One limitation of a development freeze is that the chosen setting is conditional on the fixed forecast tapes and rule family. This is legitimate for the stated algorithm comparison but is not a general guarantee about an optimal horizon or sample count.

## Real experience versus model computation

Preparation records 208 native history weeks. The fixed-policy grid used 1,107 additional hidden-world operating weeks; the rule grid used 3,671. Their combined total is 4,778, but assigning all 4,778 to either individual comparator would overstate its requirement. The model-tuned rule uses the shared 208-week history and synthetic tuning; it does not require the candidate scores from those additional trials. All arms may be granted access to the full initial evidence bank, while minimum required experience is reported separately.

The term operating experience here means executions of the synthetic hidden native world, not observations from a real depot. Repeated policies on paired disturbances are separate operating trials but not new independent exogenous seeds.

I checked every pruned preparation row against the best complete row in its family. All stopped rows have accrued nonnegative cost already above that incumbent's full two-seed cost. Every recorded preparation stop is `dominated_accrued_cost_bound`, rather than a numerical exception or resource cap. The retained partial trajectories are valid lower bounds; no completed cost is fabricated. Two fixed candidates and two rule candidates completed; all other candidates were bounded away. This supports best-in-the-declared-grid selection, not global policy optimality.

Initial synthetic tuning is a one-time cost shared by the model-rule arms; subsequent tuning is counted whenever a record-driven model change triggers it. It must remain visible in lifetime accounting rather than being reduced to the near-zero weekly rule-selection time. Actual wall time, process CPU time, native weeks, simulated weeks and candidate forecasts measure different costs and should not be added as though they were the same quantity. Warm Numba times exclude separately identified compilation.

## Safeguard and policy comparability

The planner's catch-up safeguard restricts opening-backlog decisions to preventive quota four. The rule baselines can choose any legal quota. This is a deliberate difference in policy class and is disclosed; it is not a physical requirement of the depot. It may explain losses even under a correct model. The same-state diagnostic flags comparator actions excluded by the guard, while the self-model diagnostic separately varies it.

The tuned continuation is a fixed rule, not an exact forecast of the primary controller's future weekly replanning. The separate self-model protocol makes correct continuation literal by deploying the tuned rule for the remaining weeks of each finite cycle. That diagnostic must not be described as an exact behavioral model of the main weekly-replanning agent.

## Same-state diagnosis and limits

When the correct-model planner loses to a simple comparator, the diagnostic samples disagreement states from its saved trajectories. It computes both first actions from the same snapshot, with additional paired futures. A refitted comparator is updated from the same delivered records along that path, making the hypothetical comparison information-consistent.

The short/short-without-terminal/immediate/52-week comparisons can distinguish local sampling, terminal-proxy and horizon/continuation effects. They hold the current law fixed and use a common rule continuation in the long comparison. Thus they are local first-action valuations, not an exact causal decomposition of the full 104-week cost gap or a perfect-information optimum. The declared sample uses the first eight disagreements from each of the first two evaluation seeds; it may concentrate before a change. Findings must report that sampling rule and refrain from generalizing it to every late changed-state decision.

Reusing final states for a labelled post-hoc explanation is legitimate, provided it does not change the frozen setting or get presented as another independent efficacy sample.

## Failure handling and reporting condition

The episode loop retains every attempted prefix and marks a failed/stopped cumulative cost as a lower bound. Final tables must retain failure counts. If a final run fails, a table's `mean_cost` field is a mean of accrued lower bounds, not a complete-horizon mean. Paired intervals omit incomplete pairs and are consequently conditional on completion. They cannot replace the all-attempt accounting. If all final arms complete, these prospective limitations do not alter that sample's cost comparison.

The new study remains offline and all implemented controls are computed diagnostics. Nothing in this review establishes live LLM construction, diagnosis or repair competence.
