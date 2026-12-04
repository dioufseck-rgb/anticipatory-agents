# V0.6: models, commitments and facility work

## The question

Can an LLM use models of its environment and its own means of acting to recognize a discrepancy, revise the relevant belief, rebuild a persistent plan, and improve an actual task outcome? A changed explanation alone does not answer that question. This version records the model, the plan that used it, accepted commands, physical consequences, and predictions submitted before those consequences.

The experiment operationalizes a small part of the proposed self. The agent includes the LLM controller, its models and beliefs, chronological memory, a numerical scheduler, and its owned command adapter. Its self-representation refers to the same agent that contains that representation. It also identifies the world model and the model dependencies of the installed plan. This is a finite graph of owned representations; it does not require an infinitely expanded representation of itself.

The environment consists of physical demand, battery and feeder physics, the shared service resource, and newly released jobs. Locating the command adapter inside the agent boundary makes a delivery discrepancy an error in its model of its own execution process. This boundary is declared, rather than discovered or justified as the only possible boundary.

## The task

An hourly historical electricity-demand series drives the background load of a simulated facility for one new 24-hour period. At the start the controller can inspect the preceding 1,008 hours. Its initial predictor is the average for the corresponding clock hour over the previous seven days (`mean7`). The trace is scaled using only the first 168 source observations. The real data and its transformations are documented in `data/facility/provenance.json`; the battery, job workload, prices, limits and interventions are simulation assumptions.

Three jobs require 18 kWh of service on one shared 1 kW resource:

| Job | Released at hour | Due at boundary | Required service | Individual rate limit |
|---|---:|---:|---:|---:|
| A | 0 | 8 | 5 kWh | 1 kW |
| B | 4 | 14 | 6 kWh | 1 kW |
| C | 10 | 22 | 7 kWh | 1 kW |

Only released jobs are visible. Every released job is mandatory. The workload leaves six nominal service-hours by the end of the 24-hour episode, or four through the last deadline at hour 22. These capacity counts ignore release windows, background demand, feeder limits and battery losses; they do not establish feasibility on the held-out day.

The facility has a 4 kWh battery initially at 2 kWh, 1 kW charge/discharge power, 95% efficiency in each direction, a hard 1.8 kW grid-import limit and a 1.2 kW soft threshold. Background service has priority, followed by requested job service in deadline order, then requested battery charging. Battery discharge can support service. There is no energy export.

Tariffs are 0.10 at clock hours 0–5, 0.30 at 17–20, and 0.18 otherwise. Imports above the soft threshold incur an additional 0.75 per kWh, and battery throughput costs 0.01 per kWh. All costs are arbitrary simulation units. Final battery inventory receives the fixed credit `0.171 * (final_soc - initial_soc)`. There is no hard final-charge target.

## Commitments and time

Each installed schedule issues one hourly pulse containing battery power and requested job service. Acceptance fixes a pulse's readiness; an accepted pulse cannot be cancelled by a later model or schedule change. The adapter delivers at most one oldest due pulse per hour. If no pulse arrives, the interval has no requested job service or battery action. Pulses are not held setpoints.

During interval `h`, the system makes released jobs eligible, issues and accepts the installed pulse, delivers the oldest due pulse, executes the physical interval, then records deadlines at boundary `h + 1`. A deadline at `d` snapshots work remaining after interval `d - 1`. Later completion cannot erase that shortfall. Late backlog and final backlog remain separate outcomes.

The controller may advance one to four hours, inspect execution receipts, evaluate a proposed world formula against the current formula on elapsed data, revise models, or install a replacement plan. Each diagnostic advances one simulated hour while the existing plan continues. Revisions and installations take no simulated time but consume separate budgets. The live controller has three diagnostics, eight revision operations and eight plan installations including the supplied initial plan. Actual LLM wall-clock latency is not modeled as simulated time.

The current world formula can become computationally invalid as its input history changes. That failure appears as an unavailable current forecast with a public computation error. The model and existing plan remain in place, and the controller can submit an explicit correction. The runtime does not substitute a preferred formula.

## Controlled situations and information

The three predeclared situations share the same historical source day and initial conditions. The clean case has no intervention. The demand case adds 0.6 kWh to each background interval from hour 6. The delay case changes the readiness delay of pulses accepted from hour 6 from zero to one hour. The controller receives neither the situation label nor the intervention time.

Ordinary telemetry includes actual background demand, grid imports, battery state, job progress, its own issued commands, and the installed plan's predictions. Inspection buys recent delivery receipts and currently pending acceptance records after its one-hour cost. Ordinary planning derives a hypothesized pending pipeline from issued commands, its execution belief, and previously inspected records. It never receives the true queue implicitly.

The same numerical scheduler serves all causal agents. It solves successive linear programs for background shortfall, future deadline shortfall, late backlog, final backlog, then adjusted energy cost. The controller authors bounded forecasting formulas and chooses execution delay 0 or 1; it does not directly solve the schedule or change the external objective. Revising a model leaves the installed plan unchanged. A plan's dependency IDs reveal which models and released jobs it actually used.

## Evaluation

The primary outcome is the lexicographic vector of background energy unserved, energy unfinished at deadlines, late-backlog area, final backlog, and adjusted cost. Comparisons use a 1e-6 tolerance to avoid treating tiny LP residue as a substantive service difference. Low expenditure caused by failing to do work is not an operating success.

Two fresh LLM contexts run each situation. This yields six controller trajectories on one exogenous day, not six independent days. Their assignments, runtime, data, scoring and control rules are hash-bound before prospective operation. Raw responses and all accepted/rejected transitions are retained. Exact replay reuses those recorded decisions; it does not reproduce fresh inference.

Ordinary controls keep the fixed model and replan every four hours, keep it and replan hourly, or use an hourly four-residual correction rule with three charged receipt inspections. A privileged reference receives current execution delay and queue. A hindsight reference receives future background demand and all job specifications and removes execution delay. It is an optimistic physical relaxation, not a causal controller or an exact optimum for the delayed system. Controls have larger planning/revision budgets, so comparisons measure complete procedures rather than equal computation.

At every replan whose models differ from the installed plan's dependencies, a retrospective local evaluator compares the new plan, retention of the old plan, and a new plan built from the prior model IDs at the same observed state. The interval ends at the next factual replan or episode end. Physical start, accepted queue, public evidence and future physical inputs are held fixed. Subsequent LLM choices are not regenerated. These are local plan effects, not estimates of whole-policy causal effects.

Inspection evidence must remain in the old-model comparison. A currently pending pulse plus FIFO can already produce the same one-hour delivery pipeline under delay belief 0 or 1. A verbal delay correction may therefore be redundant for that particular plan even when inspection and replanning are useful.

The design tests bounded model use, correction and planning. It does not isolate the self-reference pointer, establish a benefit from that pointer, demonstrate open-ended model construction, measure consciousness, or establish general performance on real facilities. The next experimental step should follow the actual failure modes found here, with new days and independently frozen conditions.
