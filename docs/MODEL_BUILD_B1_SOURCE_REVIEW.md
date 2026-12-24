# B1 generated-source review

Review date: 23 December 2026. This is a post-freeze source inspection by the
research assistant, not independent human certification. It did not change
admission, repair any accepted artifact, or feed information to an actor.

## Three distinct claims

1. **Behavioral correctness:** does the predictor return the required completion
   records for the tested requests?
2. **Native execution:** does every prediction call actually run PythonPDEVS?
3. **Mechanistic representation:** are the scheduling consequences derived by
   the DEVS transition structure, or computed before the simulator starts?

The six public checks and 96 hidden traces per artifact test the first claim.
Worker instrumentation checks the second. Neither establishes the third.
All three artifacts were admitted and passed their 96 hidden traces. Their
sources differ materially on the third claim.

| Build | Accepted attempt | Implementation | Source SHA-256 |
|---|---|---|---|
| 1 | 2 | Successive completions derived in atomic transitions | `ee86c3f7febdef053b8504a6b6ec658712efb79380ebaf52f6583be7c54f9845` |
| 2 | 1 | Complete schedule calculated first, then replayed through a coupled DEVS network | `e76c8960079b47104df36e24e4b9ef9a64e044314ce97c45ead7733e9bec6b5c` |
| 3 | 1 | Complete schedule and gaps calculated first, then replayed through a coupled DEVS network | `990d55e8aff28ae38bde630a591862ec64defbe37b7d80e4942ac0f38ae5b399` |

Build and attempt numbers in this document start at one. Raw record directories
and filenames use zero-based indices.

## Build 1: autonomous atomic predictor

[Accepted source](../results/model_build_b1/live/models/build_1.py).

The fixed ordered job list and operational origin are model parameters. The
state contains the next job index, elapsed operational clock, next completion,
time advance, and completion ledger. There are no input or output ports.
Completion records are observations of terminal model state, not port messages.

For next job i, elapsed clock c and origin t0, the next start and finish are
derived as:

```
start_i = max(c, release_i - t0)
finish_i = start_i + duration_i
ta = finish_i - c
```

The constructor initializes only the next completion. At each internal event,
the model records that completion, advances c and the job index, and derives the
following completion. At exhaustion it passivates with infinite time advance.
The output function is empty and does not mutate state. The wrapper calls the
native simulator and then reads the completion ledger.

This is an autonomous atomic DEVS predictor over the declared fixed-order query
interface. The engine invokes the completion transitions. The stored clock is
consistent with its event advances; there is no independently executing event
loop. Waiting and service are combined into one time advance, so intermediate
arrival or start states are not exposed. That is adequate for this narrow
completion-trace interface, not evidence of a general interactive scheduling
model. It has no run-time intervention or hot-state migration interface.

### Rejected first attempt and repair

[Rejected source](../results/model_build_b1/live/models/build_1_attempt_1_rejected.py).

The initial source/collector design returned a dictionary as an output port's
value. Parallel DEVS uses a list of messages at each port. The public admission
procedure rejected this attempt with a generic ValueError. A separate isolated
post hoc replay reproduced the collector TypeError: iteration treated dictionary
keys as messages. This detailed diagnosis was not supplied to the builder.

The second attempt changed the representation to the autonomous atomic model
above. The builder received only the public failure feedback, within its allowed
three-attempt construction budget. Both attempts were charged. This is evidence
of construction-time revision after a failed check; it is not a demonstration of
detecting or repairing changed laws during operation.

## Builds 2 and 3: precomputed schedule replay

[Build 2 source](../results/model_build_b1/live/models/build_2.py) and
[Build 3 source](../results/model_build_b1/live/models/build_3.py).

Before constructing the DEVS root, `_build_schedule` or `_build_plan` iterates
through the entire ordered job list. It computes all starts, finishes, and
event offsets or gaps. This is the ordinary fixed-order scheduling recurrence.

The autonomous source's state then contains those already-computed records and
an index. Its time advance selects the next precomputed gap, its output function
emits the corresponding completion in a proper Parallel DEVS message bag, and
its internal transition advances the index. A passive collector accumulates
messages through an explicitly coupled port. A termination condition stops the
native run after all records arrive.

These are valid DEVS **replay networks**, not evidence that PythonPDEVS was
unused or that the predictions are wrong. The consequential scheduling
calculation, however, has already finished before native simulation starts.
Their outputs therefore support construction of a correct specialized predictor,
but provide weaker evidence for synthesis of the scheduling mechanisms within
DEVS transitions. The models remain in the assigned arm; excluding them after
seeing their sources would change the trial retrospectively.

## What the current admission gate does and does not establish

The public contract required a real native model, pure output functions, and
engine-owned elapsed time, and prohibited an unrelated dummy simulation. It did
not supply a machine-checkable rule distinguishing a completion-event model
from a schedule compiled into a replay network. Source review must therefore
accompany the numerical results. It would be misleading to label all three as
equally strong successes at mechanistic DEVS synthesis.

A future study should decide prospectively whether schedule compilation is an
allowed representation. If the research question specifically concerns dynamic
mechanism synthesis, its contract and review rubric should require the relevant
state progression in transitions, a pure wrapper, and the chosen intervention
interface. Such requirements and their checks must be frozen before collection.
They must not be introduced now to reclassify numerical admission or rerun only
unfavorable artifacts.

This source review itself does not establish external validity, mathematical
equivalence for every possible input, or independent publication certification.
