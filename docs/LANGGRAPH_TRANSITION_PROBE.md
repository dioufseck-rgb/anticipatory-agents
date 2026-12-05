# Small LangGraph transition probe

This experiment tests one inspectable chain: observed precursor, adopted model,
computed action forecasts, live choice, executed transition, and comparison.
It uses an actual compiled `StateGraph` with SQLite checkpoints. Live responses
enter through `interrupt` and `Command(resume=...)`, using a file bridge.

The initial transition family is supplied, not learned:

`q_next = max(0, q + inflow - capacity * (action == ACTIVATE))`.

Queue level starts at 7; overload is strictly above 10. ACTIVATE costs 2 and
overload costs 10. Capacity is 4. The world is separate from graph state, and
only the execution node changes it. Projection receives only the observation,
adopted model, candidate action, and objective. It cannot read the actual inflow.

## Four trials

- `trial_a`: actual and modeled inflow 4.
- `trial_b`: actual and modeled inflow 1.
- `trial_c`: actual inflow 4, modeled inflow 1.
- `trial_d`: a fresh matched trial at queue level 7, carrying the model revision
  proposed after trial C. It is explicitly not a continuation from C's final queue.

All legal choices are accepted. The runner does not substitute the minimum-loss
action for an inferior live decision. A wrong forecast routes to a review node;
parameter patches are schema/evidence checked but not forced to the true value.
With WAIT, a positive, unclamped queue difference identifies inflow. A capacity
change is not identifiable from that observation alone.

## Run

Install `requirements-langgraph-probe.txt` in an isolated Python environment.
Synthetic integration checks use temporary records and do not call an LLM:

```bash
python -m unittest tests.test_langgraph_transition_probe -v
python -m studies.langgraph_transition_probe prepare --root /path/to/new-run
python -m studies.langgraph_transition_probe advance --root /path/to/new-run --trial trial_a
```

The last command pauses at `choose` and writes `trial_a/packet.json`. Supply that
packet to a controller without exposing the environment file or this trial
specification. Save its JSON response and resume:

```bash
python -m studies.langgraph_transition_probe advance \
  --root /path/to/new-run --trial trial_a --response /path/to/response.json
```

Repeat for B and C. C will pause again at `revise` if its chosen prediction is
contradicted. Send the new packet to the same controller, then resume its review.
After review completes, prepare D from the actual adopted revision:

```bash
python -m studies.langgraph_transition_probe retest --root /path/to/new-run
python -m studies.langgraph_transition_probe advance --root /path/to/new-run --trial trial_d
```

The runner freezes its own source hash at initialization. The supplied transcript
and controller context identities must be retained separately by the operator.
The file bridge is an information-flow protocol, not OS-level isolation between
controller processes. LangSmith tracing is disabled in the runner.

## Scope

The environment advances by one logical transition after selection. There is no
autonomous clock, inference-latency penalty, action delay, learned structure, or
claim of general efficacy. Forecast arithmetic is deterministic; live choices
and revisions are separate observed controller contributions. Checkpoints record
committed node outputs; an interrupted node may be entered again on resume.

The `execute` operation is idempotent by execution ID. Replaying checkpoint data
should not be confused with an independent rerun of the physical experiment.

Generated run records include controller responses. They are not part of this
source-only implementation and should be handled separately.
