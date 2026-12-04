# Thermal domain: independent prelive design audit

## Status and scope

This document audits the declared synthetic thermal experiment before fresh LLM episodes. It records design choices, control definitions, identification assumptions, and limits on interpretation. It contains no prospective LLM outcomes. Engineering fixtures and ordinary controls can be run before the freeze to validate implementation; they are not evidence about fresh LLM performance.

The intended pilot has four constructed conditions: unchanged dynamics, greater heat loss, weaker heater gain, and both changes. Each condition receives one fresh LLM context. Code, case data, control rules, metrics, controller instructions, and the analysis procedure must be frozen before those contexts begin. A new version is required if a substantive defect discovered during operation changes any of those components. A corrected run should retain its predecessor and explain the correction.

The domain adds a continuous temperature, a latent persistent heater state, a public future schedule, and recurrent control. It still uses the shared kernel for explicit model adoption, immutable prepared plans, evidence references, count budgets, and decision validation. The experiment tests whether that structure transfers to this task. It does not establish consciousness, unrestricted self modification, general learning, or calibrated building control.

## Public information and model ownership

The public task supplies 24 ten-minute intervals; current room temperature; a future outdoor-temperature forecast; the occupancy and tariff schedules; synthetic required temperature bands; known heater retention `rho`; allowed powers 0, 0.5, and 1; and provisional initial estimates of loss, gain, and residual heater output. Case labels, actual parameters, their change time, and actual latent heater state are private. Four case conditions initially produce the same public packet when the controller identity is held constant.

The supplied model family is:

\[
q_{t+1}=\rho q_t+(1-\rho)g u_t,\qquad
T_{t+1}=T_t+a(O_t-T_t)+q_{t+1}.
\]

Here `q` is a retained heating contribution in degrees Celsius per interval, not a calibrated thermal-energy quantity. The environment model owns loss rate `a`. The execution model owns gain `g` and a residual-heat estimate anchored at a specified clock. That estimate advances through the recorded public commands. The actual heater state advances independently in the simulator. The controller's finite self representation names its owned models, prepared behavior, expectations, memory, and controller role; this ownership description is not an unrestricted recursive implementation of a self.

Public weather forecasts are exact in the pilot. Actual outdoor weather remains separately stored and is revealed for the completed interval. The distinction is architectural, not forecast uncertainty in this pilot. The model family and identification equations are supplied to every controller. Consequently, successful fitting demonstrates use and correction of an offered representation, not discovery of the physical equations from unrestricted experience.

## Timing and anticipation fairness

`occupied[i]` chooses the band for the temperature **after** interval `i`, at clock `i+1`. Both the anticipatory planner and thermostat use that same first required band. The thermostat does not receive an artificial one-interval delay. It ignores later bands when selecting power, whereas the anticipatory planner can prepare for future occupancy and exploit the known weather and tariffs.

The six-interval planner enumerates all permitted command sequences under the currently owned model and ranks them by required-band violation, then electricity cost. Replanning uses the current observed temperature and owned residual heat estimate. This is receding-horizon predictive control when the controller replans at each boundary; it is not a globally optimal controller for the complete episode. The solver has no terminal value beyond its planning horizon.

All agents begin with the same supplied anticipatory plan, which counts as one installation. A thermostat explicitly replaces it before moving and therefore uses one additional installation over a full episode. The common allowance of 32 installations covers this difference: a 24-interval thermostat run requires 25, a predictive run without diagnostic intervals 24. Planning and model revisions consume count budgets but zero simulated time. The design does not charge actual LLM or solver wall-clock latency; it therefore compares decisions under the declared simulation clock, not real-time computation efficiency.

The reusable controls accept smaller budgets for boundary tests. Once the installation budget is exhausted, they advance the installed commands and then the zero-power fallback. In particular, a caller-supplied plan budget of one cannot replace the common initial anticipatory plan with a thermostat. Such a run is a restricted-budget fallback test, not the declared thermostat comparison above.

Prepared commands have absolute interval indices. Advancing, measuring, or revising a model does not reschedule or regenerate them. An expired plan produces the documented zero-power fallback until the controller explicitly replans. The controller must manage this behavior; a local retained-plan comparison must also report its fallback intervals.

## Identifiability and the cost of evidence

A temperature residual alone does not uniquely separate wrong loss, wrong heater gain, and a wrong latent heat estimate. In a single ordinary interval these effects can produce the same observed temperature change. A discrepancy is evidence of model mismatch under the forecast and family assumptions; it is not by itself a certificate identifying the cause.

Both diagnostics measure the heater contribution before and after their own interval. `inspect_heater` executes the prepared command. `test_heater` overrides that interval to full power. Neither reports the true model coefficients or adopts a revised model. Given the returned measurements, the known family yields:

\[
\hat g=\frac{q_{t+1}-\rho q_t}{(1-\rho)u_t},\qquad
\hat a=\frac{T_{t+1}-T_t-q_{t+1}}{O_t-T_t}.
\]

Gain identification requires nonzero power and `rho != 1`; loss identification requires a nonzero inside/outside temperature difference. The pilot uses noiseless measured quantities and a known, fixed `rho`, with coefficients constant over each measured interval. Under those assumptions one measured, powered interval can identify both coefficients. This is intentionally favorable identification. With noise, small denominators, time-varying coefficients within an interval, wrong retention, or an inadequate model family, the same algebra need not be reliable. The ordinary adaptive control refuses degenerate or out-of-bounds estimates, but no statistical parameter uncertainty is estimated.

The diagnostic's measured `heat_after_c` is also a current-state measurement. Updating gain alone while carrying a stale heat estimate need not immediately correct the next temperature forecast. Explicitly adopting the measured heat anchor addresses that separate source of error. The comparison of execution models consequently changes both gain and the anchor when both were revised; it cannot isolate gain correction alone.

Every diagnostic consumes one of four diagnostic counts, one ten-minute interval, and the actual energy and temperature consequences of its command. Forced full-power testing may itself warm the room at a useful or harmful time. A better subsequent comfort score cannot be attributed solely to information without accounting for that intervention. The test interval appears in the same physical ledger and episode score as all other intervals. A future measurement-only versus matched-heating intervention experiment would be required to identify the information benefit separately.

The required decision sequence is evidence, explicit model adoption with cited evidence, then explicit plan installation. Evidence receipt does not adopt a model; adoption does not replace a prepared plan. Current-model forecasts are recorded before the physical transition, and evidence IDs refer to records that already exist. Confidence labels remain the controller's claims. The kernel checks references and legal values, not whether a cited source logically proves a proposed coefficient.

## Ordinary controls and privileged reference

All ordinary controls receive only the same public packet and invoke the same decision API, with four diagnostics, eight revision operations, and 32 plan installations. They are deterministic rules declared before the LLM pilot:

| Control | Operation | Purpose |
|---|---|---|
| Reactive thermostat | Install one current-band thermostat command, advance one interval, repeat. Never revise a model. | Tests a simple reactive strategy with correct schedule indexing. |
| Fixed-model predictive | Replan over six intervals at every boundary, retain supplied coefficients and latent-state recurrence. | Separates future planning from model correction. |
| Adaptive predictive | Monitor the current-model one-step residual. Above 0.02 C, spend a full-power measured interval if a repair and later controlled interval remain possible; infer loss and gain, adopt both plus the measured current heat anchor, and explicitly replan. | Tests an ordinary model-based repair rule using the available public information. |
| Current-truth reference | Privately consult current true loss and gain before a transition. Only when they differ from owned coefficients, explicitly revise those values and adopt the current actual heat state, then replan through the normal API. | Provides a clearly privileged finite-horizon reference with current information, not a matched controller or an optimal bound. |

The adaptive trigger is a declared engineering threshold for noiseless toy data. It is not tuned on fresh LLM outcomes and is not claimed to be robust under sensor noise. The control cites its diagnostic and linked observation. A diagnostic already adopted at the current clock is marked through its evidence citations so that the same pre-adoption discrepancy does not trigger another test.

The current-truth reference has uncharged parameter and state information and avoids detection delay. It retains normal revision and plan limits and does not consult future parameter changes when selecting a command. Its setup citation is explicitly described as a placeholder for evaluator privilege, not a measurement certificate. It only refreshes a heat anchor when current coefficients differ; it is a reference for the declared pilot with correct initial heat, not a universal state oracle. Its score is not guaranteed to be the best achievable score because it uses the same finite horizon and discrete commands.

No claim of LLM superiority follows from successful repair, particularly if the ordinary adaptive rule already identifies the same model. The useful questions are whether the LLM can use the public evidence, preserve the distinctions between evidence/model/plan, control the new persistent process, and where its decisions depart from a simple declared rule.

## Scoring and model correspondence

Primary score is total required-band violation in degree-minutes, including both occupied and unoccupied requirements. Electricity cost is secondary under a lexicographic comparison. The occupied and unoccupied contributions, energy in kWh, and time are also reported separately. The synthetic occupied band is 19–21 C and the unoccupied band 16–23 C. These are experiment choices, not health recommendations or validated operational settings.

This objective makes a reduction in total band violation preferable to any reduction in cost. Reports should therefore show both components rather than imply that a large arbitrary scalar penalty encodes a universal preference. Completing 24 intervals is an execution outcome; it does not mean all temperature requirements were met. A nonzero violation score must remain visible.

Prediction accuracy must be reported separately from task performance. A more accurate model can select similar commands, and a mistaken model can accidentally produce useful action. The runtime records three distinct expectations when available:

- **Current-model one-step prediction:** conditional on the current observed temperature, owned heat estimate, actual command, and forecast outdoor value.
- **Prepared-plan prediction:** created when the installed plan was prepared; scored only where its indexed command matches the command actually executed. Its available sample count can differ because a forced diagnostic may override the command.
- **Optional controller prediction:** an independently submitted next-temperature forecast before an advance, scored for its first physical interval.

One-step current-model accuracy benefits from resetting observed temperature every interval; it does not establish accurate open-loop trajectories. Prepared-plan and fixed-action multi-step checks address different questions. Aggregate MAE should not silently compare different sets of covered intervals, and optional LLM prediction coverage should be displayed with its score.

## Local branch and fixed-command analyses

At a factual replan following model adoption, the evaluator can clone the pre-replan physical checkpoint and compare five continuations: install using the current models; retain the previous environment model; retain the previous execution model; retain both previous models; or retain the installed plan. Previous models are the versions recorded in that installed plan's dependencies. They need not be the immediately preceding entries in the model registry.

All branches start at the same clock, observed temperature, actual residual heat, and future physical realization. The four installations preserve the factual planning policy. Each branch executes up to six prepared intervals with no later diagnostic, revision, or replan. The retained-plan branch keeps its existing commands and can exhaust into zero power; its fallback count is exposed. These are **local frozen-plan interventions**, not full alternative adaptive policies, and their outcomes must be named accordingly. Selecting a historical model in an evaluator branch is an intervention, not a fictional factual controller revision.

A separate correspondence check takes the actual-replan branch's exact power sequence and forecasts it under the four model combinations. It holds commands and the initial observed temperature fixed. Each combination uses its own modeled residual heat estimate; private true heat is not inserted into an ordinary prediction. Comparing these predictions with the same physical trajectory reveals model correspondence without conflating it with different chosen commands. The execution combination still bundles gain and heat-anchor changes. A clean prediction improvement and a local task improvement are separate findings, neither a global performance guarantee.

The factual event replay must reconstruct the stored decisions and results before accepting these analyses. Immutable plan hashes, recorded expectations, and event reconstruction provide auditability. An event's recorded rationale is not itself causal evidence; the physical replay and explicit model/plan dependencies supply the local comparison.

## Claims permitted by this pilot

The pilot can show that a common agent architecture supports an additional domain, that a given controller did or did not perform a coherent evidence-to-model-to-plan sequence, and that the adopted representations corresponded better or worse to particular fixed-command continuations. It can compare declared controls on four deterministic constructed conditions and expose the cost of diagnosis, detection delay, and stale prepared behavior.

One fresh LLM episode per condition cannot establish reliability distributions, statistical superiority, robustness to wording or sampling, real-world HVAC performance, noisy identification, forecast uncertainty, or transfer to arbitrary model families. Condition coverage is deliberately small. These limitations should remain in the final report even if all four runs complete and the models become exact. Future tests can introduce measurement noise, wrong retention, uncertain forecasts, conflicting objectives, multiple thermal zones, and independently repeated controller contexts after this version's results are recorded.
