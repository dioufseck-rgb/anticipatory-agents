# Reconstructed Depot-2 world API

New implementation, not recovery of unavailable source.

`world.default_law()` returns a dict: `arrival_rate=4.5`, `productivity=1.0`, `productivity_cv=.15`, `failure_rate=.01`, `failure_extra=0`, `new_type_share=0`, `ordinary_work_mean=4`, `new_work_mean=10` (evaluator truth; fitted unknown-type prior must use observed ordinary mean), `seasonality=[.75,1,1.25,1]`.

`world.initial_state(week=0)` returns JSON state with `week`, `jobs`, `active`, `cost`. Jobs: integer `id`, `kind` (`pm`, `repair`, `corrective`), `job_type` (`PM`, `ordinary`, `new`), absolute-hour `release`, `due`, `work`, `remaining`, `start` (null if unstarted), `last_failure_week`.

`world.step(state, action, law, seed, week=None, native=True)` and `independent.step(..., native=False)` return `(next_state, public_record)` without input mutation. Actions `(hours, quota)`: hours32/40/48, quota0/2/4. Week defaults to state week.

Records: week, action, cost, cost_components(labor,delay,incident), arrivals(list), completions(list id/kind/job_type/time/work/release/due/start), end_jobs, active, productive_work, busy_hours, pm_exposure, ordinary_count, corrective_count. No hidden marks/laws/onsets.

`independent.forecast_values(state, actions, law, forecast_seeds, horizon, continuation='heuristic', rule_params=(1.2,4,16), safeguard=True, terminal=True)` returns `{values: [candidate means], samples: [[cost per seed]], forecast_weeks: count}`. First candidate action followed by fixed continuation. Constant forecast law within horizon. Terminal remaining-work liability is an explicit approximation.

`independent.rule_action(state,law,params=(1.2,4,16))` shared coverage/reserve/deferral rule. `independent.heuristic_action(state,law)` reconstructed legacy-style continuation. Numba forecast kernel uses separate transition/service logic from native DEVS.

`world.current_law(condition,week,onset=48)` evaluator-only: no_change,workload,capacity,failure,new_type. Never pass change timing or labels into fitted/repaired policy.

Corrective arrivals include `source_id`. `pm_exposure` is the sum of overdue ages in days at eligible daily noon checks. It is an explicitly supplied conventional statistic, not discovery of a failure mechanism. Numeric core is frozen after the qualification receipt in results/depot2-rebuild/world-qualification.json.
