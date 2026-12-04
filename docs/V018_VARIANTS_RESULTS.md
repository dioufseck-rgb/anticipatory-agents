# v0.18 Step 1: simple rules reproduce the gap-9 exception goal

Date: 3 December 2026. **Post-hoc policy hypotheses, fixed before 768 new
deterministic outcomes. No new live LLM episodes.**

## Main result

The smallest successful feature set is uniquely **`reproject + topup`** among
the eight prespecified combinations. It reaches the gap-9 exception at fee
0.20 in **45 commands and 13 paid cycles**. The three retained live controllers
used 38 commands and 11, 11, and 12 cycles. The simple rule therefore matches
goal completion on this fixture; it does not match live efficiency or establish
identical reasoning.

Across the full 96-cell grid, this combination reaches **four cells the original
look rule did not**, but **loses one original goal and newly strands in that
cell**. It has 79 total goals versus the original's 76. Both benefit and harm
are part of the result.

The unchanged zero-switch implementation reproduces all 96 preserved v0.16
outcomes and the compared timing/energy ledger metrics. Every new raw native
record is retained, all 768 native invariant audits pass, all energy ledgers
reconcile, and there are no rejected submissions.

## 1. Mechanism in the original recordings

The source-record comparison is inherited from the v0.17 recording-only
analysis and extended here with explicit classifications. Its source bytes
remain unchanged. The matched position is `[21,1]`, where `projector_look`
stops after learning that the station at `[23,1]` is empty and a lower depot
at `[21,3]` exists.

| Trace | Matched boundary | Reserve | Current action | Owned model update at that boundary |
|---|---|---:|---|---|
| Live 1 | Tick 23, decision 7, `[21,1]` | 2.30 | `S,S,EAT,E` | Withdraw the contradicted and farther station claims; project lower food at `[30,3]` and restore a weakened station alternative at `[32,1]`, both 0.60 |
| Live 2 | Tick 23, decision 7, `[21,1]` | 2.30 | `S,S,EAT,E` | Withdraw both station claims; project lower food at `[30,3]` at 0.60 |
| Live 3 | Tick 23, decision 7, `[21,1]` | 2.30 | `S,S,EAT,E` | Withdraw both station claims and capture the lower depot; delay new projection until decision 9 |
| `projector_look` | Tick 29, decision 8, `[21,1]` | 2.10 | Stop | Integrate the new evidence and withdraw the empty station claim |

For each live trace, the full pre-update owned map, post-update owned map,
pending sensor evidence, exact action, rationale, anticipation, and source
pointer appear in `navigation-v0.18-mechanism-recordings.json`. The boundary CSV
includes the exact rationale and anticipation text. This distinguishes what
was in the owned map from a newly delivered observation awaiting integration.

The mechanism codes are multi-label, not competing exclusive explanations:

- **(c) Meal scheduling and (d) route/batch alignment explain the immediate
  advantage in all three traces.** Earlier, at `[12,1]`, each controller ends
  `E,E,EAT` at `[14,1]`, replaces the now-stale continuation, and starts the next
  paid cycle with `EAT,E,E,E`. Since the last refill, live pays one fee before
  `[21,1]`, while the projectors pay two. The extra 0.20 determines whether a
  fresh decision plus `S,S,EAT` costing 2.20 is affordable.
- **(a) Reprojection supports later route preparation.** It occurs immediately
  at the matched boundary in live 1 and 2 and later in live 3. All ultimately
  predict `[30,3]`; that claim is false. Actual food at `[28,3]` appears in time
  and supports revision. Plan shadows demonstrate influence on particular
  preparations, not episode-level necessity of that projection.
- **(b) A new unobserved-food bet is not needed for the matched current batch.**
  Its meal is at newly observed, affordable `[21,3]`. Earlier approaches had
  already crossed the old-food return frontier, and later continuations remain
  uncertain, but simply relaxing a fallback return requirement cannot create
  the missing 0.10 at the original stopping boundary.

All traces learn the rough cost 1.25 at decision 1. The projector bootstrap
detour adds four moves but its energy effect is erased by the first common
refill; it is not the later reserve explanation. `projector_commit` additionally
passes the revealing receipt inside its batch and tries to eat at empty food.

## 2. The factorial results

`R` denotes the observed-offset reprojection rule, `B` the outbound-only
exploration fallback, and `T` the meal-boundary/fee-restoration scheduling
bundle. Definitions were fixed in `V018_VARIANTS_PROTOCOL.md`. In particular,
`T` is not an isolated extra-EAT intervention.

| Features | Gap-9 exception at fee 0.20 | Commands / cycles | Goals, all 96 cells | New goals | Lost goals | New strandings |
|---|---|---:|---:|---:|---:|---:|
| None | Stopped | 29 / 9 | 76 | 0 | 0 | 0 |
| T | Stopped | 41 / 13 | 77 | 1 | 0 | 0 |
| B | Stranded | 9 / 3 | 1 | 0 | 75 | 95 |
| B + T | Stranded | 10 / 3 | 1 | 0 | 75 | 95 |
| R | Stopped | 29 / 9 | 78 | 2 | 0 | 0 |
| **R + T** | **Goal** | **45 / 13** | **79** | **4** | **1** | **1** |
| R + B | Stranded | 9 / 3 | 1 | 0 | 75 | 95 |
| R + B + T | Stranded | 10 / 3 | 1 | 0 | 75 | 95 |

The focal fixture is a member of the grid, not an additional rollout. These
counts are deterministic cell counts, not estimates of population reliability.
Stopped outcomes retain the original v0.15 semantics and are not silently
reclassified as certified safe stops.

### Why the two-component rule succeeds

With `T`, the rule reaches `[12,1]` at reserve 2.30 and then repeats the key live
schedule: `E,E,EAT`, followed by `EAT,E,E,E`, followed by four east moves. It
reaches `[21,1]` at 2.30 and can descend to the observed lower depot.

`T` alone later advances safely to `[25,3]`, where no farther refill is yet
visible, then returns and stops. `R` supplies the additional conditional route
through a projected lower depot at `[30,3]`. On the resulting approach, actual
food at `[28,3]` is observed and replaces that speculative continuation. Thus
the combination supplies both the immediate energy margin and a supported
route for further inspection.

Its earlier bootstrap and its blanket meal-boundary rule use more commands
than the live controllers. The result is sufficiency of these two fixed
additions for the outcome, with the stated efficiency gap retained.

### The exact gains and harm of R + T

| Fee | Gap | Layout | Original look outcome | R + T outcome |
|---:|---:|---|---|---|
| 0.05 | 9 | Exception | Stopped | Goal |
| 0.10 | 9 | Exception | Stopped | Goal |
| 0.20 | 9 | Regular | Stopped | Goal |
| 0.20 | 9 | Exception | Stopped | Goal |
| 0.40 | 4 | Exception | Goal | Stranded |

The harm has a concrete mechanism. At gap 4, fee 0.40, reprojection eventually
adds an unobserved food claim at the goal `[17,3]`. The unchanged look rule
therefore ends a batch at `[17,1]`, its first sensor-entry point. `[17,1]` is
itself a confirmed depot, but reserve is only 0.20 and the next decision costs
0.40. The already-prepared EAT would have run within the current paid cycle
had the batch continued. Ending it early strands the agent before that meal.
This shows how an additional speculative claim can cause a harmful observation
boundary even when the predicted food is not needed for immediate survival.

`R` alone supplies the two low-fee gap-9 exception gains; `T` alone supplies the
gap-9 regular gain at 0.20. Neither alone reaches the focal exception at 0.20.
There are no additional gains or harms at fee zero for these three variants.

### Why the bet intervention does not isolate late betting

The registered `B` switch applies whenever a full conditional goal route is
unavailable, including initial acquisition. It greedily selects an informative
outbound location without requiring an observed-food retreat. In the focal
world it starts along the plain lower corridor:

```text
S,S,E,E  -> [3,3]
E,E,E,E  -> [7,3]
E        -> [8,3], stranded
```

The second station becomes visible during the second batch, but by the time
control returns the agent has passed the useful recovery point. Although the
two-station recurrence can then be installed, it cannot repair the reserve.
The four `B` combinations therefore fail before the later mechanism is tested
in 95 of 96 cells. Their only goal is the fee-zero gap-3 exception.

These failed rules remain in the population. The finding concerns this globally
permissive fallback and its interaction with delayed receipts. It does not
establish that a targeted, evidence-sensitive bet at the late frontier would
fail. No such replacement rule was introduced after observing these outcomes.

## 3. Prediction accountability and interpretation

The preregistered focal predictions correctly anticipated failure of the two
single additions and success of `R+T`, but incorrectly anticipated success of
`B+T` and `R+B+T`. The early acquisition failure explains that error. The whole
prediction table matches 383 of 768 outcomes, including 96 known baseline
reproduction rows; among the 672 genuinely new variant rows, 287 match the
registered point predictions. Most nonfocal predictions were explicitly low-
confidence no-change expectations, not estimates fit to candidate outcomes.

The result narrows the earlier claim. An LLM is not required to attain the
gap-9 exception goal once these two operational rules are supplied. The live
controllers still reached it more efficiently than this specified variant.
The successful variant's extra food claim is itself false, and its one new
stranding shows that explicit model construction can change observation timing
in harmful ways. Neither success nor added complexity establishes calibration.

The eight-combination experiment attributes differences to the specified
switches. It cannot prove that these switches are the unique explanation of
live reasoning, that all possible simple policies are covered, or that the
topup bundle's components have separately identified effects.

## 4. Integrity and reproduction

Freeze SHA-256:

```text
c9ff8d0b62f3e4893cfa8c6747cb1f995f60b720ac29b397ad1e04d015bb4f62
```

The freeze occurred at 16:12:28 UTC on 3 December 2026, before the first new
variant-population rollout. Eleven synthetic helper tests passed before it;
the frozen source and test files remain unchanged. All 768 compressed raw
record digests and uncompressed content digests verify. Every raw state passes
the inherited native invariant evaluator, and the aggregate file remains
unchanged by postrun analysis.

From the project root:

```bash
python3 scripts/run_navigation_v018_variants.py verify
python3 -m unittest tests.test_navigation_v018_variants -v
python3 scripts/analyze_navigation_v018_variants.py
```

The outcome runner deliberately refuses to overwrite retained rollouts. A new
explicit output directory can be supplied for a deterministic reproduction;
that reproduction must remain labeled separately from the original 768 cells.

Artifacts under `results/v018/variants/`:

- `navigation-v0.18-variants.json`: complete 768 rows, all contrasts and cell lists.
- `navigation-v0.18-variants-rollouts.csv` and `...-comparisons.csv`: tidy tables.
- `navigation-v0.18-variants-audit.json`: all 768 invariant checks and eight focal traces.
- `navigation-v0.18-mechanism-recordings.json` and `...-boundaries.csv`: the three
  original live boundaries, owned maps, actions, rationales, and mechanism codes.
- `raw/*.json.gz`: all native final states and complete histories, with digests.

The original v0.16/v0.17 recordings and reports remain unchanged.
