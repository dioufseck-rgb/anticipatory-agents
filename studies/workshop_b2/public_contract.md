# B2 construction contract

Build a standalone Python module exporting `advance(state, action, until,
outcomes) -> state`. Use PythonPDEVS 2.4.2. Inputs and outputs are JSON-compatible.
Never mutate inputs. Raise ValueError for an illegal action or time reversal.

The workshop has two machines and one technician. A job uses a machine through
setup, processing, inspection and any rework. Setup and inspection each also
occupy the sole technician. Processing and rework leave the technician free.
Processing completion creates `await_inspection`, not machine availability.
Inspection is a separate action. Its first result is `outcomes[job]`, default
`pass`. A first failure starts rework immediately. Rework completion again awaits
inspection. The second inspection always passes. Only passing inspection marks
the job done and frees the machine. All work is non-preemptive.

State: `now`, `jobs` keyed by ID, `done` mapping completed IDs to finish times,
and two `machines`. Jobs contain release, setup, process, inspect, rework, due,
weight. Durations are strictly positive; parameters and times are half-minute
multiples. Machines contain job (null if idle), phase, end (absolute deadline or
null), inspections (completed failed inspections for this active job, initially
zero). Phases: idle, setup, process, await_inspection, inspect, rework.

Action is null, `["start", machine_index, job_id]`, or `["inspect", machine_index]`.
Apply it immediately at the snapshot's time. Start requires an idle machine,
available technician, released job that is neither active nor complete.
Inspect requires await_inspection and available technician. A null action is
allowed. All input snapshots are valid, settled states after events at `now`.
Process every completion through and including `until`, including all ties,
before returning the settled state. Never automatically choose a new job or
start inspection. Completion times in `done` are actual times, not `until`.

For every successful call construct and run native Simulator.simulate(). Export
only the settled operational snapshot; each call may create a fresh engine at
elapsed zero, retaining absolute deadlines and remaining commitments. All
mutable DEVS control state belongs in self.state. Output functions are pure;
Parallel DEVS ports carry message lists. The wrapper may restore state and read
results, but must not precompute the future schedule. Phase progression,
resource occupation/release and readiness must occur in DEVS transitions.
An autonomous atomic representation of both machines is allowed: explicit
component ports are not required in this stage. Document the state and transitions
in source comments. Native-call counts alone will not establish source admission.

Return JSON with exactly one key, `source`, holding the entire module text.
Public examples and feedback may be used for up to three attempts. Hidden checks
are unavailable and never feed back into repair. No other files, network,
credentials, evaluator code or reference source are available to generated code.
