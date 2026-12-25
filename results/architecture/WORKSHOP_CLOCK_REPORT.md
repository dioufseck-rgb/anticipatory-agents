# Running clocks in the coupled workshop: implementation and findings

25 December 2026. C2-WORKSHOP-0 development milestone. No LLM calls; API cost **USD 0**.

## Result in relation to the research goal

The workshop now continues physically while the agent deliberates. It can test
whether deciding before a known event helps, what attention costs, and how a
poorly timed computation closes an opportunity. This removes a major limitation
of the old paused-clock harness.

The first result is bounded: **proactive timing helps under deliberation delay,
but a strong simple event timer captures nearly all the operating-cost gain**.
The richer timer sometimes saves attention. It can also lose because a report
starts another computation across its planned alarm. These results do not yet
establish that an LLM can build, maintain or profit from this model over a lifetime.

## What was built

| Component | Implemented behavior |
|---|---|
| Native workshop | Two machines, shared technician, five jobs, setup/processing/inspection/rework, non-preemptive commitments and private inspection outcomes |
| Phased agent | Waking, computation, report settling, validation and proposal output; the plant advances during computation |
| Report boundary | Typed reports mapped into visible state with observation/receipt times and numeric sequence ordering |
| Projection | Known dynamics run to action availability; every operational action is withheld if that projection crosses an unseen inspection outcome |
| Four clocks | Report-driven, separately tuned periodic, simple next-event alarm, model-derived alarm |
| Action admission | Version and physical-legality checks before a proposal becomes a commitment |
| Evidence | Per-assignment checkpoints, complete traces, independent physical/norm audits and lossless deduplication |

The primary action selector is the same supplied priority rule in every arm.
The simple timer uses the next known event; the model timer advances known
transitions until the legal-action set changes. Both use the same projected
post-action state and known decision delay. The distinction is how they choose
an alarm, not who receives better action values or future inspection results.

Each decision consumes a fixed declared delay, including a forced or no-action
decision. Every idle report can trigger work, including action receipts.
Attention charges count every decision start. This is a controlled service-time
model, not a measurement of LLM latency. The norm is weighted tardiness plus
declared terminal loss for unfinished jobs, with attention added in the same
synthetic loss units. No conversion to dollars is claimed.

## Qualification and design

- **148 tests and 133 subtests passed**, including the original workshop suites.
- **12/12** report-driven zero-delay episodes reproduced the legacy committed
  action sequence, action times, completion state and operating cost.
- The frozen grid ran **1,440 assignments**: 576 tuning and 864 development.
  Eight tuning cases selected the periodic interval; twelve distinct development
  cases compared all four clocks under eighteen attention/report/delay settings.
- Four additional computed-selector diagnostics used complete paired simulation
  futures. Both report-driven diagnostics reproduced their legacy counterparts;
  the model-timed diagnostics tied their costs at zero delay and full reporting.
  They are engineering checks, not a new model-versus-LLM experiment.
- All **1,456 assignments**, including **108 unfinished report-driven episodes**,
  remain in the archive. The latter are the same twelve development cases across
  nine silent-readiness settings, not 108 independent cases.
- A separate archive pass reconstructed **514 unique traces**, verified **49,405
  physical/action records**, **16,063 committed actions** and **6,815 first-inspection
  revelations**, and recalculated all 72 summary rows and 18 tuning choices.

The grid took approximately 192.5 host seconds. This measures the offline
implementation run, not an LLM speed gain. No exact optimal timing reference was
established, so the roadmap's 10%/5% headroom gates remain open.

## Main comparison

Mean operating loss on the same twelve development cases, with full reporting
and no attention charge:

| Delay per decision | Report-driven | Tuned periodic | Simple timer | Model timer |
|---:|---:|---:|---:|---:|
| 0 | 23.917 | 23.917 | 23.917 | 23.917 |
| 0.5 | 42.083 | 38.333 | 30.125 | 30.125 |
| 2 | 98.167 | 96.000 | 80.167 | 79.750 |

At delay 0.5, proactive timers reduce the sampled mean loss by 28.4% against
report-driven control. The richer model timer adds no operating benefit over
the simple timer there. At delay 2 its advantage over the simple timer is only
0.417 loss units: **one case wins, one loses, ten tie**. For these two timers,
the same underlying trajectories recur across attention settings, which must
not be treated as independent replications. The periodic comparator can change
its selected interval when the attention charge changes.

With silent readiness, a report-only controller can run out of wake-ups and
leave jobs unfinished. Its large terminal losses establish the importance of
some proactive wake mechanism in this constructed setting. They do not establish
the need for a rich model: both timers and the tuned periodic policy complete
all development operations.

When attention costs one loss unit and delay is 0.5, silent-readiness mean total
cost is **61.125 for the simple timer versus 59.458 for the model timer**. Both
have the same operating loss, 30.125. The difference is fewer decisions, averaging
31 versus 29.333. With full reporting and zero delay, report-driven control is
cheaper than either timer when attention is charged: extra alarms have no
operating benefit in that regime.

## Post hoc diagnosis of three retained traces

These examples explain recorded outcomes. They were selected after the run and
are not additional confirmatory experiments. Case indices are zero-based.

### Useful anticipation: case 9, delay 2, full reporting

Both policies start D at time 2 and C at time 4. The simple timer schedules an
alarm at 5 for C's setup completion at 7. A receipt-triggered computation runs
from 4 to 6, overtakes that alarm, and induces another computation from 6 to 8.
That work produces no useful action.

The model timer predicts that C's setup completion will not change the legal
action set. It skips that alarm and plans work at 7 for D's readiness at 9.
D's inspection consequently starts at **9 instead of 10**. Subsequent actions
retain this one-unit advantage.

| Job | Due | Weight | Simple completion / loss | Model completion / loss |
|---|---:|---:|---:|---:|
| D | 17 | 5 | 11 / 0 | 10 / 0 |
| C | 14 | 2 | 19 / 10 | 18 / 8 |
| E | 22 | 2 | 26 / 8 | 25 / 6 |
| A | 22 | 1 | 36 / 14 | 35 / 13 |
| B | 12 | 1 | 44 / 32 | 43 / 31 |
| **Total** | | | **64** | **58** |

Both worlds have the same first-inspection outcomes: A, B and C fail; D and E
pass. The model timer also uses 21 decisions instead of 22. The gain comes from
avoiding work that interferes with a useful decision window, not a better job
priority rule or early knowledge of inspection results.

### A timing loss: case 4, delay 2, full reporting

Both policies make identical commitments through the start of the final job A
at time 34. A's setup ends at 37 and processing ends at 40. The model timer plans
to start deliberation at 38, in time to inspect at 40.

But the setup report at 37 starts a no-action computation lasting until 39.
The agent misses its planned start at 38. A's inspection starts at **41** and
finishes at **43**. The simple timer happened to be computing from 36 to 38 when
the setup report arrived; it can start inspection at **40**, completing at **42**.

Other job completion times are identical: D 9, E 17, B 27 and C 31. A has due
time 14 and weight 1, so the single late unit raises operating loss **76 to 77**.
Both use 21 decisions. The model predicts physical timing correctly; mandatory
report-triggered computation interferes with its alarm. This is evidence for
separating report assimilation from the decision to deliberate again.

### Pure attention saving: case 6, silent readiness, zero delay

Both policies execute the same eleven commitments and finish the same jobs at
the same times, with operating loss 2. The simple timer wakes 28 times; the model
timer wakes 24 times. The omitted no-action alarms are:

| Time | Predicted readiness | Why no action becomes available |
|---:|---|---|
| 5 | E ready for inspection | Technician inspecting A until 6 |
| 8 | A rework complete | Technician setting up D until 9 |
| 13 | D ready for inspection | Technician setting up B until 14 |
| 16 | B ready for inspection | Technician setting up C until 18 |

At attention charge 1, total cost falls **30 to 26** with unchanged operation.
This is the clearest selective-attention mechanism in the probe. A simpler
resource-aware alarm rule might reproduce it; that comparator remains open.

## Next scientific step

Freeze a new comparison that separates **receiving a report** from **starting
deliberation**, applies a shared forced/no-action fast path across clocks, and
includes a resource-aware simple timer. Preserve these results and use fresh
cases. Establish an information-matched timing reference or a justified bound
before declaring headroom. Only then is the timing architecture ready to carry
the intended live LLM mapping, model evaluation and maintenance experiments.

## Reproduction and provenance

The frozen runtime is published as commit
`4251e64928b2002c664769f151eb8e8f83f83997`. Its source tree is identical to local
pre-run freeze `5490058610c2710ce512e15428813a7b73abe323`, recorded in the manifest;
both have tree `2f5791bc06ebb3b2547151bf8411547350023e0c`. The publishing route
generated different commit metadata. The manifest additionally binds 28 source
hashes, package versions, cases and outcome streams.

From the repository root, after the dependencies in the
[runner guide](../../studies/situated_agent/README.md) are installed:

```bash
python scripts/audit_workshop_clock_archive.py results/architecture/workshop-clock-001
python -m studies.situated_agent.workshop_clock_experiment --out results/architecture/workshop-clock-local
```

The first command reads and verifies the retained evidence. The second runs the
frozen design afresh; use a new output directory. Neither needs an API key or
Docker. The supplied model is native PythonPDEVS; the physical audit uses the
independent calendar implementation.

Artifacts: [full grid report](workshop-clock-001/REPORT.md),
[manifest](workshop-clock-001/manifest.json),
[summary](workshop-clock-001/summary.csv),
[runtime audit](workshop-clock-001/audit.json),
[archive audit](workshop-clock-001-archive-audit.json),
[captured test result](workshop-clock-001-tests.json),
[protocol](../../docs/C2_WORKSHOP_CLOCK_PROTOCOL.md),
[DEVS specification](../../docs/WORKSHOP_CLOCK_SPEC.md).
