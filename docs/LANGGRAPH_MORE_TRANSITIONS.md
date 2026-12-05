# Two further transition probes

These are small mechanism demonstrations following the queue transition probe.
They are separate from the repository-steward study. They do not estimate an
effect size or establish the value of memory in an open-ended task.

The graph computes forecasts from supplied models, interrupts for a live
controller response, acts in a separate environment, and compares the receipt.
The environment's actual parameters never enter a controller packet except
through permitted observations. All schema-valid legal choices are accepted;
correctness and optimality are assessed afterward.

## Timing and the self model

A temperature starts at 70. An autonomous heat pulse adds 15 at simulated tick
10. A temperature strictly above 80 at any point through tick 15 incurs a
once-only loss of 20. Modeled deliberation takes two ticks. This is an explicit
simulation assumption, not the provider's measured response time.

| Action | Cooling after command | Action cost |
|---|---|---:|
| WAIT | None | 0 |
| COOL_NORMAL | Remove 10 after the modeled normal delay | 1 |
| COOL_FAST | Remove 10 after one tick | 4 |

Two matched cases differ only in the normal action delay and its correct self
model. With delay 3, normal cooling completes at tick 5 and costs 1. With delay
12, it completes at tick 14, after the heat pulse has already caused a breach;
its terminal temperature is still 75 but its loss is 21. Fast cooling costs 4.

The forecast sorts a prospective event list. A separate actual interpreter
executes an event heap and schedules cooling when the command is issued. Heat
events can occur during modeled deliberation. Heat precedes cooling at a tied
timestamp, and the intermediate state counts for the threshold test.

This is a small explicit event calendar, not a full DEVS implementation or a
simulation driven by real LLM wall-clock latency.

## Diagnosis and the value of an observation

The model family is `q_next = max(0, q + inflow - effective_capacity)`.
An engine-issued setup ACTIVATE moves the queue from 7 to 9, although the old
model (inflow 4, capacity 4) forecast 7. The live controller did not choose this
setup action, and setup costs are outside the evaluated decision.

Two supplied hypotheses have equal prior probability:

| Hypothesis | Inflow | Capacity | Setup outcome |
|---|---:|---:|---:|
| World changed | 6 | 4 | 9 |
| Capacity changed | 4 | 2 | 9 |

The setup receipt alone cannot distinguish them. The same hypotheses and
initial packet are supplied in both actual environments. Parameters remain
stationary from setup until the next control transition.

From the actual queue 9, CONTINUE costs 1 and uses current capacity; SURGE costs
6 and temporarily adds four units of capacity; REPAIR costs 2 and restores
capacity to four, retaining the repaired capacity afterward. A next queue above
10 adds loss 20.

A probe costs 1 and advances no simulated time. CHECK_ARRIVALS reads arrivals
from the completed setup interval. CHECK_QUEUE reads the unchanged queue.
Predicted observations group the supplied hypotheses, then the projector
computes posterior-weighted control losses for every group.

| Initial choice | Expected total loss under supplied prior |
|---|---:|
| CHECK_ARRIVALS, then conditional control | 5 |
| SURGE now | 6 |
| CHECK_QUEUE, then conditional control | 7 |
| REPAIR now | 12 |
| CONTINUE now | 21 |

After a probe, a second live response chooses a pre-control model and action.
Retaining the mixture is allowed; a nonseparating probe never requires an
unsupported single-cause attribution. Unsupported candidate adoption and
inferior action choices also remain legal and are scored afterward.

The pre-control diagnosis and post-action capability are recorded separately.
For example, diagnosing capacity 2 and selecting REPAIR produces an expected
post-action capacity of 4. SURGE does not permanently alter capacity.

## Run

Install `requirements-langgraph-probe.txt` in an isolated environment. Then:

```bash
python -m unittest tests.test_transition_thermal tests.test_transition_diagnosis tests.test_langgraph_more_transitions -v
python -m studies.langgraph_more_transitions prepare --root /absolute/new/run
python -m studies.langgraph_more_transitions advance --root /absolute/new/run --trial case_a
```

At an interrupt, give only the immutable `*_packet.json` to a fresh live
controller, then resume with its schema-valid JSON response:

```bash
python -m studies.langgraph_more_transitions advance --root /absolute/new/run --trial case_a --response /absolute/response.json
```

Repeat for `case_b`, `case_c`, and `case_d`. Diagnostic cases may interrupt a
second time after a probe; keep the controller's context for that receipt and
response. An immediate control ends the case without forcing a probe. There
are four fresh controller contexts and at most six responses.

Source hashes freeze all three executing modules before collection. SQLite
checkpoints, packets, responses, receipts and exported states allow the run to
be inspected without reissuing actual actions. Stable execution identities
make an action or probe idempotent on a retried node. Controller evidence
restriction in a shared workspace is a protocol boundary, not OS isolation.

Keep live research records private. This source document specifies the
demonstration and its mathematical predictions; it does not embed a raw live
session or present the projections as empirical evidence.
