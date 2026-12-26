# Depot-1 offline delivery

25 December 2026. Branch `architecture/situated-agent`. No paid API calls were made. Depot-0's 40-run pilot and the E8 paid pilot remain on hold.

The requested implementation is present, with an important negative finding: **searching all 6,561 quarterly plans adds no value over choosing among nine constant plans in these three development settings.** Selecting the best constant plan still uses an engineered model fitted to public records. This is not evidence that an LLM can choose that plan unaided; it is evidence that the large quarterly action space does not itself supply the intended difficulty.

## Delivered

- `DEPOT1_PROTOCOL.md`: reasoning-only difficulty probe, three-arm main design, failure accounting, artifact measures and continuing-operation design.
- `DEPOT1_INTERFACE.md`: native strict function calls, bounded retries, separated output items, worker isolation, token/dollar reservations and limitations of offline qualification.
- `studies/depot1/`: world, independent reference, packet generator, offline comparisons, interface/provider, scoring and proposed assignment schedules. Generated code runs only in the reused isolated worker. Live provider construction is disabled in this offline release.
- `results/depot1/offline-001/packets/D207.json`: one complete example packet for review; D101 and D319 are also retained.
- `results/depot1/offline-001/REPORT.md` and `comparison.csv`: full comparison, paired uncertainty and physical outcomes.
- `results/depot1/probe-plan/`: frozen proposed pricing/probe assignments and an **unapproved** approval template.

## Result in synthetic annual dollars

| Setting | Full-information best found | Packet-fitted best found | Tuned constant plan | Current/fallback | Reserve rule | Averages | One-quarter lookahead |
|---|---:|---:|---:|---:|---:|---:|---:|
| D101: easy | 11,652 | 11,652 | 11,652 | 16,041 | 11,652 | 11,652 | 11,652 |
| D207: variable load | 25,477 | 25,477 | 25,477 | 32,792 | 27,543 | 31,161 | 37,792 |
| D319: stronger feedback | 20,858 | 20,858 | 20,858 | 34,278 | 24,382 | 29,465 | 32,676 |

Selected plans are 36 hours and no deferral in every quarter for D101, and 60 hours and no deferral in every quarter for D207/D319. All seven plans are evaluated on the same 1,024 fresh futures per setting. Searches use 64 separate tuning futures. The references minimize a finite sampled objective, not the exact stochastic expectation. The 95% intervals in the full report measure Monte Carlo uncertainty conditional on the fitted models and selected plans; they exclude parameter-fit uncertainty and do not bound optimality.

The fitted reference has an explicit structural advantage: researchers supplied the queue/stock family and candidate distributional forms. The agent receives only procedures, costs, authority and operating records. None of the reference calculations is handed to it.

Business interpretation is setting-specific, without a universal percentage gate:

- **Easy:** the ordinary rule and averages already match both searches. There is no measured operating benefit here to pay for additional planning computation.
- **Variable load:** averages leave about $5,684/year on the table relative to the selected fitted plan, equivalent to 7.3 quarterly staffing increments at $780 each. The reserve rule leaves about $2,067, but the tuned constant plan recovers the entire measured difference.
- **Stronger feedback:** the corresponding averages gap is about $8,607, equivalent to 11.0 staffing increments, and the reserve-rule gap is about $3,523. Again, varying the plan quarterly adds nothing beyond the tuned constant plan.

These are scale comparisons, not claims about a real depot's prices or a principal's universal willingness to pay. A $780 increment is twelve technician hours at the supplied $65/hour. Smaller improvements may matter in other operations. The current plan loses in all three settings; its paired excess-cost intervals are approximately $4,389 [$4,366, $4,412], $7,315 [$6,972, $7,659] and $13,420 [$12,972, $13,867]. Failed agent runs will use that plan and remain failures regardless of cost.

## Verification and limits

The combined Depot-1, Depot-0 and reused-provider suite passed **101 tests**; the log is `results/depot1/all-offline-tests.log`. Nine scripted native-call cycles (three packets × three arms) passed, including six executions in the real isolated worker. Their summary is `results/depot1/packet-interface-002/summary.json`. Scripted tests are plumbing evidence, not LLM results. Additional tests exercise malformed calls, multiple calls, code errors, timeouts, the single schema retry, late responses, isolation loss, cost limits and uncertain submissions.

The offline world audit contains 756 scalar-versus-vector metric checks with maximum absolute discrepancy below 7.3e-11. An additional independent review checked 480 quarter-delay quantities within 6.9e-13. The world is explicitly a continuous-time event/calendar queue with quarterly maintenance stocks, **not a DEVS implementation**. Adjustable dials cover work volume, repair variability, failure coupling, fleet size, independent technician pools and authorized plan subgrids. Multiple pools are separate queues with no cross-pool dispatch; the three delivered settings use one shared technician.

The code worker exposes `/work/packet.json` as the direct public object, standard-library Python and bounded per-decision files. It has no network, repository, evaluator or credential access. Its live native-API interaction remains untested: the first reasoning-only pricing calls would qualify final submission, not the live code-tool loop. A later code-enabled paid check needs separate authorization. Public message boundaries are retained; private reasoning contents are omitted.

Six historical programmes generate each packet. Completed-only durations may understate work when long repairs remain unfinished. Distributional families, fit grids and synthetic procedures are assumptions. Frozen file hashes and canonical worker-packet hashes intentionally use different byte encodings; the interface summary records both. No future evaluator results or hidden parameters are sent to an agent.

## Price and approval decisions

Proposed model: `gpt-5.4-2026-03-05`, high reasoning, up to 32,768 output tokens per generation, six generations and 900 seconds per decision. All three future arms share those ceilings and a $5 decision cap. Official standard nonregional rates were verified on 25 December: $2.50/input million, $0.25/cached-input million and $15/output million; requests whose conservative context allowance exceeds 272,000 tokens are stopped rather than underpriced.

Illustrative single-call costs are $0.10 for 10,000 input/5,000 output tokens and $0.30 for 30,000/15,000. Fifteen such calls would be $1.50–$4.50, before extra generations. This is not a measured Depot-1 price; code/tool exchanges and reasoning can cost more. Depot-0's four calls cost $0.20219, but did not price a successful tool loop.

Decisions requiring approval:

1. **Whether to price the three current development packets now**, acknowledging the constant-plan limitation, or first design a separate offline version with seasonal workload/budget tradeoffs. The current probe remains useful for checking whether reasoning alone identifies the appropriate constant plan; it cannot demonstrate the value of complex quarterly planning.
2. If pricing proceeds, approve only **three reasoning-only runs, at most $15 total and $5 each**. Stop and report prices/validity before proceeding.
3. After that report, separately decide on the remaining twelve probe invocations (**up to $60 additional; $75 inclusive**). The main comparison and continuing study remain unapproved designs.

## Development provenance and reproduction

Depot-0 preservation commit `e100045` records 47 unchanged file hashes, adds the frozen public/evaluator packets and sealed decisions, and excludes credentials/raw provider journals. Its evidence remains labeled pricing/interface evidence.

During offline review, a stronger constant-plan baseline was added after inspecting the selected plans. This exposed the action-space degeneracy. The one-quarter baseline was corrected to charge the actual terminal costs in quarter four, when those costs lie inside its horizon. Before that correction its D207/D319 costs were approximately $39,731/$33,667; corrected values are in the table. No LLM outcomes informed these changes. These development results are not preregistered confirmatory evidence, and all future main cases must be fresh.

From the repository root, with NumPy available:

```bash
python -m studies.depot1.offline --output results/depot1/offline-reproduction
python -m unittest tests.test_depot1_worlds tests.test_depot1_packets tests.test_depot1_interface tests.test_depot1_design -v
```

The first command uses a new destination for reproducibility; do not overwrite a sealed run. The frozen probe plan includes exact source and packet hashes. It contains no authorization to submit a paid call.
