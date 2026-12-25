# ED1 offline qualification: executable experiments for an anticipatory agent

24 December 2026. **No LLM calls or paid API usage.** This is engineering
qualification and development-case diagnosis, not an experiment showing that an
LLM can design useful model investigations.

## What now works

The agent-facing service can run legal next actions from a settled workshop
snapshot; condition on unresolved inspection outcomes; use 2, 4 or 8 event
epochs or completion; and allocate 1, 2, 4 or 8 paired replications. The
continuation rule stays fixed. All modeled phase evolution executes through
native PythonPDEVS internal transitions. The service has no optimizer, no
actual-world outcome input and no LLM client.

One service instance owns a decision's snapshot, planning stream, logical work
limit and three-round limit. Invalid experiments consume a round without
changing the operation or spending simulation transitions. Past observations
cannot be overwritten. The host invalidates the service when the real operation
changes. Each branch preserves active commitments and absolute deadlines.

The fixed experimental procedure rotates the initial action order according to
case/decision indices and completes one path per action before attempting a
second replication. This allocation does not consult action values.

This moves beyond the previous Use pilot's supplied optimal-continuation
values: the interface now accepts experimental choices and returns resulting
trajectories under a declared future policy. **An LLM has not yet made those
experimental choices in ED1.**

## Verification

All **38 relevant tests passed**: 15 new ED1 tests and 23 existing B2 tests.
They include native mechanism checks, preservation of in-flight work,
simultaneous event bags, first-failure/rework paths, rejected scenarios, stale
IDs, budget exhaustion and unchanged inputs.

On the generated offline comparisons:

- **30,295 native transition results** matched replay through the independent
  calendar implementation, including action commits and observation barriers.
- **29,437 rule decisions** matched the original B2 Use rule after converting
  between native minutes and the earlier half-minute state representation.

These counts include repeated comparisons at different caps; they are
engineering checks, not thousands of independent experimental cases. The
independent reference shares the stated workshop specification, so agreement
does not establish validity against a real workshop.

The first broad test attempt exposed missing environment dependencies in
isolated Python execution. Installing PythonPDEVS in a virtual environment and
installing the OpenAI distribution required by the mocked builder tests
resolved this. No production model semantics or historical tests were changed
to obtain passing results.

## Fixed-procedure budget check

Twenty new five-job development cases, seeds 6200000–6200019, failure
probability 0.3. Each snapshot is the third nontrivial decision encountered by
the supplied rule under a separate simulated-world stream. Planning seeds are
7300000–7300019. Each procedure requests eight replications per legal action.

| Work cap | Completed paths / requested | Cases with at least one complete paired comparison | Cases completing every requested path | Median native runtime |
|---|---:|---:|---:|---:|
| 128 transitions | 63 / 504 | 12 / 20 | 0 / 20 | 0.065 s |
| 512 transitions | 291 / 504 | 20 / 20 | 4 / 20 | 0.224 s |
| Ample: 100,000 ceiling | 504 / 504 | 20 / 20 | 20 / 20 | 0.369 s |

The ample procedure actually used a median **688.5 transitions**, not 100,000.
Eight completed replications remain eight random samples; they are not
exhaustive enumeration. Times are from this host and include simulator
initialization. A preliminary rerun gave a 0.294-second ample median; the table
uses the final archived run. These are workload measurements, not precision
benchmarks or forecasts of deployment latency.

At 128, some experiments exhaust the cap before every action has a completed
path. At 512, every snapshot has paired evidence, but most cannot complete all
eight replications for every action. The returned coverage and truncation
fields expose this explicitly.

Partial-path accrued cost is never substituted for terminal cost. A root's
`mean_terminal_cost` is withheld when any requested path remains unfinished.
A separately labeled completed-subset mean is not an unbiased estimate under
budget-dependent censoring.

## What the supplied numerical evidence can discriminate

For an **offline diagnostic**, choose the lowest sample-mean root among the
replications completed for every action. Compare that choice with an independent
exhaustive outcome enumeration under the same fixed continuation rule.

| Work cap | Diagnostic choices with complete paired evidence | Choices minimizing exact fixed-continuation cost | Mean excess cost among available choices |
|---|---:|---:|---:|
| 128 | 12 | 10 | 0.4235 |
| 512 | 20 | 18 | 0.2681 |
| Ample | 20 | 18 | 0.0490 |

The eight missing choices at 128 are not silently counted as successes. The
128 average is conditional on available evidence and is not directly comparable
to the two twenty-case averages. The 512 and ample procedures both miss the
reference minimum twice, but the loss sizes differ.

These are **neither LLM decisions nor optimal-policy regret**. They compare
first actions followed by `fixed_rule_v1`. An optimal agent could make different
later choices. The exact enumerated values are confined to the qualification
script and private-audit fields of the evidence files; they must not enter
controller prompts or tool responses.

## A concrete conditional experiment

In case 6200000, at minute 6, E and B each hold a machine and await their first
inspection. Both machines are occupied; the technician is free. E's due date
is 16, B's is 15, and both have weight 5 and two-minute inspections. The remaining
jobs must wait for a machine to become available. The decision is which unit
to inspect first.

Exact expected total costs below enumerate unresolved outcomes **with the
fixed rule for later decisions**:

| First action | Unconditional | Given E passes | Given E fails |
|---|---:|---:|---:|
| Inspect E | 27.6983 | 23.2640 | 38.0450 |
| Inspect B | **25.8800** | **20.4950** | 38.4450 |

The unconditional comparison favors inspecting B. If E is stipulated to fail,
inspecting E first becomes slightly better. The failure condition has known
probability 0.3; its simulated occurrence is not evidence about E's actual
future result. For example, the unconditional cost of inspecting B is
`0.7 × 20.495 + 0.3 × 38.445 = 25.88`.

Five of twenty snapshots had at least one unresolved job whose pass/fail
condition produced disjoint sets of best first actions. This is an illustrative
diagnostic, not an estimate of prevalence in an application domain. The worked
example was selected after inspecting the offline cases.

The native service's eight-sample unconditional/pass/fail experiments and full
event traces are retained in `conditional_example.json.gz`. Their sampled means
need not equal the exact values above. The script, not an LLM designer, chose
the conditions in this illustration.

## Implication for the research program

The query layer is ready for an agent to practice specifying experiments. The
important question is now whether the agent chooses informative comparisons,
preserves the distinction between conditions and observations, interprets
unfinished trajectories correctly, and stops investigating appropriately.

There is **no efficiency result for adaptive experiment design yet**. This
workshop is cheap enough that completing the fixed eight-sample procedure takes
well under a second at the median. Additional LLM design calls could cost more
than the saved simulation work. Retain the ample fixed reference and report
total latency and expenditure. A narrower competence finding, or a null
efficiency finding, would both be useful outcomes.

The immediate next implementation is the bounded designer and common selector,
first with mocked responses and leakage checks, then a small paid calibration
after an ED1-specific spending ceiling is recorded. Closed-loop sequential
results, model construction, model inadequacy detection and structural repair
are still outstanding.

## Reproduction and evidence

From the repository root, in an environment with the documented dependencies:

```bash
python -m unittest discover -s tests/experiment_design_ed1 -v
python -m unittest discover -s tests/workshop_b2 -v
python -m studies.experiment_design_ed1.qualify --out results/ed1/offline
```

- `qualification.json`: aggregates, per-case diagnostics, seeds, environment
  and SHA-256 hashes of the executed source files. `source_parent_commit` names
  the checked-out parent; the file hashes identify the uncommitted code actually
  executed before this result was committed.
- `fixed_experiments.json.gz`: all 60 snapshot/request/response records (20 cases
  at each of three caps). These contain normalized service responses, not hidden
  optimal action values.
- `conditional_example.json.gz`: three native experiments, their traces and
  separately labeled exact fixed-policy audit costs.
- [`README.md`](../../../studies/experiment_design_ed1/README.md): interface,
  installation, accounting and interpretation rules.

The two large record files are compressed losslessly for the repository. The
qualification command regenerates their uncompressed `.json` counterparts.
Read an archive in Python with `json.load(gzip.open(path, 'rt'))`. Compression
was applied after execution and verified by a byte-for-byte round trip; the
source hashes and numerical results are unchanged.

Do not feed qualification or example files wholesale to an agent. They contain
development diagnostics and private evaluator fields. Controller inputs must
come from the service's normalized public responses and the public state only.
