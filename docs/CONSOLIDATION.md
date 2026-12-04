# V0.9 architecture and extension contract

## Organization

The configured runtime chooses a registered domain and supplies the same
initialization, packet, decision, summary, episode, and organization interface.
It contains no domain-name branches. The shared kernel executes the common
decision lifecycle and model/evidence/plan bookkeeping. Domain modules supply
physical transitions, diagnostic timing, model validation, and numerical
planning. The bridge supplies the same external-controller and replay protocol.
Private evaluator data remains separate from controller inputs.

Configuration selects implemented components and supplies parameters; it is not
a general-purpose declarative modeling language. The shipped registrations
bundle each domain's model schemas, planner, executor, and diagnostics. Agent
budgets and scenario/initialization inputs are separate configuration sections.

## Decision transactions

The kernel renders a packet, checks its binding and the requested action,
copies state, prepares prospective records, invokes an action handler, produces
domain-compatible event records, and increments the decision index. Failure at
preparation, action, or finalization leaves the input state unchanged.

Handlers are local simulation operations. Copying state does not roll back
arbitrary real-world side effects; a future external executor would need its
own commitment and recovery protocol.

`ModelSlot` names a model-history collection, active-ID field, and optional
separate belief record. Facility/navigation retain their content-deduplication
policies and separate confidence records. Contact retains each explicit revision
as a new model version containing its evidence/confidence. Their registration,
lookup, adoption, and resource accounting share kernel operations.

Candidate registration is distinct from adoption. Adoption changes an active
model, not a prepared plan. Plan installation records the model versions and
allowed observed inputs used to compile it. Accepted facility commands remain
binding. Cited evidence must exist, but the kernel does not certify the truth of
the inference or the adequacy of its support.

## Timing retained from the original experiments

| Domain | Retained behavior |
|---|---|
| Energy | Diagnostics advance one hour while the installed schedule runs. Forecast analysis uses pre-diagnostic history; execution inspection returns later receipts. Accepted FIFO pulses survive replanning. |
| Navigation | Movement and diagnostics cost one tick. Scans sample on return. Probes do not consume a route item. A batch may continue after a failed movement. |
| Contact | Strides have atomic variable durations. Diagnostics cost 250 ms. Body calibration samples the current attempted-movement boundary. Stationary strides stop the batch; misaligned prepared commands idle until replanned. |

Model revision and plan installation consume count budgets but zero simulated
time in these experiments. LLM wall-clock time and token cost are not charged.

## Public self-representation

The common organization view is generated from registered components and owned
records. It contains agent/self references, owned model versions and active
status, installed-plan dependencies, planner/execution/controller/memory roles,
clock units, budgets, and declared operation effects and input fields. Older
model versions remain visible when a plan depends on them.

It remains available after completion and excludes the case, future demand,
actual queue, physical history, and hidden disturbance values. This is an
inspectable structural representation. It is not a learned or independently
evaluated predictor of the modeling process itself.

Original packets retain their exact wire formats. The shared bridge publishes
the common organization separately, preserving historical packet hashes.

## Configuration contract

`load_config` accepts a profile name, JSON path, or mapping and returns a complete
detached configuration. Unknown keys, duplicate keys, nonfinite numbers,
unsupported versions, invalid budgets, and unknown named conditions are errors.
Domain-specific case validation occurs at initialization. A named condition or
layout must agree with an explicitly configured custom case. Omitting the name
allows it to be inferred from the case.

`new_state(**overrides)` also accepts legacy initialization arguments for
scripted experiments. A case supplied as an override supplies its condition and
layout unless explicitly contradicted, which is an error. Overrides are private
session metadata. Saved canonical configuration is independent of the original
profile path, and the exact initialized state is retained for replay.

## Adding a domain

Trusted application code registers a `DomainDefinition` before loading its
configuration. Configuration cannot request arbitrary Python imports. The
registered agent module supplies:

```python
new_state(**initialization)
packet(state)
apply_decision(state, decision)
summary(state, evaluator=False)
public_episode(state)
```

To share the actual agent organization, its decision implementation calls
`kernel.run_decision` and uses the common model/plan/budget/evidence operations.
Expose `MODEL_SLOTS` and `ACTION_FIELDS` as the shipped implementations do.
Registration declares model record locations, public component descriptions,
clock fields, diagnostics, scenario options, and initialization arguments.

V0.9 requires environment and execution model roles and the common plan, memory,
budget, and decision fields. It supports a defined family of anticipatory
agents. The runtime tests register and execute an independent fourth counter
domain using the same kernel without modifying the core. That fixture tests
extensibility; it is not another research benchmark.

## Validation and scope

The equivalence validator verifies the retained V0.8 archive identity and loads
the old package separately. It reads nested historical sessions and replays
their unchanged raw responses through both implementations, comparing complete
states, outputs, hashes, and final artifacts. It does not change packet IDs,
remove fields, apply numerical tolerances, or perform new LLM inference.

Common conformance tests exercise evidence/adoption/plan separation, atomic
failure, hidden-state independence, prospective records before actual physics,
and organization consistency across all three profiles. Bridge tests cover
strict parsing, actual subprocess invocation, private/public projections,
checkpoint consistency, and replay tampering.

One ordinary periodic controller also runs through all three clean profiles.
It is the same callable without domain-name branches, using the declared action
fields. This demonstrates configured operation and replanning, not adaptation
or learned transfer.

The original A* and Dijkstra sources and facility LP solver are unchanged. This
preserves search tie handling, solver identities, and historical packet hashes.
Consolidating numerical algorithms, adding general forward-prediction APIs,
constructing new model families, and modeling the modeler are later changes
that can now use one agent core.
