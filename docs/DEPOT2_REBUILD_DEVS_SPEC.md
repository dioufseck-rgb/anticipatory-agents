# Depot-2 reconstructed native DEVS world

26 December 2026. This implementation was rewritten after the original local checkout became unavailable. It does not reproduce the original Git objects or claim the old numerical results. The saved reports in `docs/historical/` are historical evidence, not tests expected to pass numerically against this implementation. No paid calls are involved.

## Model and operating boundary

The world is a PythonPDEVS 2.4.2 atomic DEVS model, `DepotWorld`. One invocation advances one weekly segment. Its snapshot retains absolute time through the week number, every unfinished job, remaining work, original release/due/start times, active technician ownership and cumulative cost. A new week or year never clears work. The same job can hold the technician across a closed shift and a year boundary.

The action is `(hours, preventive_start_quota)`, with hours in 32/40/48 and quota in 0/2/4. Hours schedule four/five/six eight-hour shifts at calendar hours 0,24,48,... in the week. Quota counts new preventive starts; continuing an already active commitment needs no new quota. An idle technician chooses oldest available preventive work while quota remains, otherwise oldest available repair/corrective work. The existing active job always continues first.

## Atomic DEVS specification

The atomic tuple is `(X,Y,S,delta_ext,delta_int,delta_conf,lambda,ta)`:

- `X`: authorized weekly command on the declared `command` port. The wrapper supplies a pending initial command at its observation boundary. Mid-week replacement commands are rejected.
- `Y`: the empty output bag. Operational observations are obtained from the completed snapshot/record after the native simulator reaches the declared weekly observation boundary. The model is a process simulator, not an agent controller.
- `S`: absolute current time; open/completed-in-this-week job rows; active owner; pending command; booked hours and unused start quota; exogenous arrival index; next daily failure-check index; incremental cost/work counters; event ledger; completion flag.
- `ta(s)`: zero for command admission; otherwise time to the earliest arrival, failure opportunity, shift boundary, derived service completion or week end. Infinite after the observation boundary. `ta` is read-only.
- `lambda(s)`: empty output bag, read-only.
- `delta_ext`: validates and installs a command only at the unstarted weekly boundary.
- `delta_int`: admits the pending action, or integrates work/lateness to the next event, records completion, admits arrivals, evaluates incident opportunities, and dispatches permitted work. Service completion is derived from remaining work and productivity inside this event mechanism. No completed schedule is replayed.
- `delta_conf`: boundary command admission before the corresponding internal transition; invalid mid-week input remains invalid.

At simultaneous events, work accrued up to the instant is applied and a completion is recorded first. Arrivals and incident opportunities then occur, followed by dispatch using the shift calendar at that instant. A completed preventive job cannot cause a later simultaneous incident. Shift closure pauses service without releasing ownership. The clock is a microhour grid; derived completion time rounds upward, so it cannot complete work early.

The native simulator owns event time via `Simulator.simulate()`. The experiment chooses at weekly observation boundaries and deliberately stops the operational clock while computation runs. Computation time is measured separately, so this study does not establish a latency benefit in an independently advancing live world.

## Preserved features and explicit reconstruction assumptions

The reports specified the broad mechanisms but not every executable detail. The following are **new, declared assumptions**, not recovered source:

| Item | Reconstructed specification |
|---|---|
| Ordinary arrivals | Poisson count per week, intensity multiplied by repeating factors .75,1,1.25,1; independent arrival times uniform over all 168 calendar hours |
| Preventive arrivals | Two jobs at each weekly boundary, six work units each, due 120 hours after release |
| Ordinary work and due time | Uniform sizes 2/4/6, due 24 hours after release; a fitted mean scales the three sizes together |
| Productivity | One lognormal multiplier per week, mean 1 and coefficient of variation .15 initially |
| Corrective work | At most one incident per open preventive job per week; four work units, due 12 hours after incident |
| Failure opportunities | At noon each calendar day; probability `min(.8, failure_rate * overdue_age_days + threshold_extra)`; extra applies at 42 hours overdue |
| Base failure coefficient | .01 per overdue day at each daily opportunity |
| Candidate order/ties | Stable insertion order at equal release time; explicit action/tie choices belong to the controller |
| Random streams | Counter-keyed nonlinear 64-bit mixing of seed, week, channel and item; shared exogenous inputs for native/reference checks and paired futures |
| Terminal liability | $60 per remaining productive service-hour plus half a service duration at the job's lateness rate; an approximation, not an exact disposal cost |

Declared synthetic costs preserve the report's rates: $60 per booked hour up to 40, $90 per hour above 40, $8 per ordinary overdue calendar hour, $12 per corrective overdue hour, $.10 per preventive overdue hour, and $200 per incident. Lateness accrues continuously while a job remains unfinished, including off-shift hours. Actual horizon-end work is carried in snapshots; the planning liability is not silently added to accrued operating cost.

`current_law` is evaluator-only. Separate streams change arrival intensity to 6.5, productivity mean to .7, or add .35 threshold hazard. The new-category stream makes 40% of ordinary arrivals type `new` with mean ten units. That category shares the existing job schema and is distribution/category novelty, not schema synthesis. The clearance mechanism is dropped. Controllers must not receive the condition label, hidden onset, future marks or current true parameters unless explicitly designated as a privileged correct-model diagnostic.

Ordinary and new work means are separate model parameters. Fitted models can estimate them from observed jobs and must use an ordinary-work prior for an unseen type. Supplying the value ten to an uninformed fitted model would leak the hidden mechanism.

## Independent execution and information boundary

`independent.py` is a separately coded array/event implementation compiled with Numba. It shares action validation, serialization vocabulary and exogenous tape generation with the native model, but not dispatch, transition, service or cost-integration code. Its batched forecasts execute the same event law. This is a functional cross-check, not independent empirical validation of the synthetic depot.

Forecast values pair all first actions on the same seeds. The future model remains fixed within each rollout, and continuation is either a declared catch-up heuristic or the tuned rule. A safeguard can restrict future preventive quotas when maintenance is open; this is an imposed decision rule, not a physical readiness rule. The exact first-action admissible set and safeguard must be reported equally for comparators.

Public records contain actual arrivals, categories, work requirements, due/release times, completions, incident source links, work delivered, busy hours, visible backlog and costs. They omit seeds, random marks, hidden laws and change timing. `pm_exposure` is a stated conventional statistic: the sum of overdue ages in days at eligible daily checks. Using this statistic gives the conventional estimator the supplied age-hazard structure; it is not discovery of that structure. Snapshot eligibility memory is stripped by `public_state`; at a weekly boundary it is immaterial to next-week failure eligibility.

## Qualification

The executable tests check 520 native/reference weeks across five conditions, year-end non-preemption, JSON continuation, conservation of work, immutable input snapshots, pure time/output functions, estimated new-category work requirements, and equality of batched forecasts with repeated independent steps. Stream sample moments/cross-channel correlation are diagnostics against a collapsed generator, not a proof of stochastic independence or security.

A two-week, no-arrival/no-failure fixture enumerates all 81 authorized action sequences, includes the regular preventive arrivals, and requires all work finished. It checks whether initial preventive deferral has real value under the declared costs. Native and independent execution are compared for every plan. Exact fixture values and runtime measurements appear in `results/depot2-rebuild/world-qualification.json`.

Run `python3 -m unittest discover -s tests -p 'test_depot2_rebuild_world.py' -v`. The scientific experiment must record source hashes after qualification and report a new result if they change.
