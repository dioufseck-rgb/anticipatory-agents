# B1 public construction and decision contract

One worker serves a finite set of jobs. Each job has a unique string `id`, a
nonnegative `release`, positive `duration`, a `due` time, and positive `weight`.
All times are minutes. Durations and future releases are known and deterministic.
Jobs are independent except for the shared worker. There are no setup times.
Only released jobs may start; a running job must finish without interruption.
The worker may idle. Total cost is the sum over jobs of
`weight * max(0, finish - due)`. No terminal reward or other cost applies.

At each decision the worker is idle. Choose `start:<id>` for an unfinished,
released job, or `wait` to advance to the next release of an unfinished job.
After completing the chosen job, or reaching that next release, choose again.
The supplied legal-action list is authoritative. Completed jobs stay completed.
Persist useful numerical notes in the `worksheet` string (maximum 4000 chars).
The environment does not advance while an API request is in flight in B1.
Elapsed computation time is measured separately, not converted into tardiness.

## Builder output

Return a JSON object with exactly `source`, a string containing one complete
Python module. Do not return markdown or a reasoning narrative. Implement:

```python
def simulate(request: dict) -> list[dict]:
    ...
```

`request` has `jobs` (the unfinished job dictionaries), `now` (the current time),
and `order` (a nonempty sequence of distinct job IDs from `jobs`). Predict the
fixed order. For each job, wait until both the worker and job are available,
then perform its entire duration. Return exactly one record per ordered job:
`{"id": "A", "start": 2.0, "finish": 5.0}`. Do not compute costs or choose actions.
Use fresh model state for each call. Calls occur repeatedly in the same process.
Support a subset of jobs in `order` and nonzero `now`.

Use real PythonPDEVS 2.4.2. Each `simulate` call must construct and run a native
DEVS model through `pypdevs.simulator.Simulator.simulate()`. The harness performs
the norm evaluation and order enumeration outside your dynamics model.

Available API: subclass `pypdevs.DEVS.AtomicDEVS`; set `self.state` in its
constructor; define `timeAdvance()`, `outputFnc()`, and `intTransition()`.
`outputFnc` precedes the internal transition and must not mutate state.
An external transition `extTransition(inputs)` receives port-to-message-list
bags in Parallel DEVS; `self.elapsed` is time since the prior transition.
`math.inf` passivates an atomic model. Ports use `addInPort`/`addOutPort`.
A `CoupledDEVS` contains components via `addSubModel` and connects their ports
with `connectPorts`. Set `Simulator(root).setClassicDEVS(False)` for Parallel
DEVS. `setTerminationCondition(callable(clock, root))` can end a run when a
passive collector has received all outputs. The engine owns elapsed time.
Do not implement a separate event-loop clock and call an unrelated dummy model.
The simulator begins at elapsed time zero; preserve `request['now']` as the
operational origin. Python's standard library and PythonPDEVS are installed.
Network, credentials, evaluator source, and host files are unavailable.

Public checks exercise release waiting, contention, nonzero origin, subsets,
one job, and repeated queries. Their input and expected traces accompany a
construction request. Up to three construction attempts are allowed. Only
public-check feedback is returned; no evaluation-case feedback is supplied.

## Decision output

Return JSON with exactly `action` (a legal action string) and `worksheet`
(a string of at most 4000 characters). A model arm also receives computed
remaining costs under optimal fixed-order continuation, derived from its
predictor. Use these as evidence, not as a commitment about future actions.
The worksheet arm receives the same state, legal actions, rules and its own
retained worksheet, without prediction values. All arms choose again after
each executed action. Invalid decisions execute the same supplied dispatch
fallback: highest weight/duration among released jobs; otherwise wait.
