# Saved depot agent runs

| Run | Agent | World | Weeks |
|---|---|---|---:|
| 51990208368 | constitution | stand-in | 12 |
| 52007170610 | control | stand-in | 12 |
| 52037913507 | direct | stand-in, lower productivity from week 48 | 93 (cap reached) |

These three used a stand-in depot with guessed settings, since removed. Its code is in
the commit named in each manifest. **They are engineering evidence only and must not be
combined with runs on the rebuilt Depot-2.** Later runs name their world in the manifest.

## Rebuilt Depot-2

| Run | Agent | Condition | Prices | Past / future | Weeks | LLM cost |
|---|---|---|---|---|---:|---:|
| 52130824716 | constitution | lower productivity from week 48 | higher_labor | 1 / 1 | 104 | $1.85 |
| 52153672610 | control | lower productivity from week 48 | higher_labor | 1 / 1 | 104 | $1.57 |
| 52156785824 | direct | lower productivity from week 48 | higher_labor | 1 / 1 | 104 | $10.26 |
| 52202622502 | constitution, $5 budget (reached in week 59) | lower productivity from week 48 | higher_labor | 2 / 2 | 104 | $4.18 |
| 52219795229 | constitution | lower productivity from week 48 | higher_labor | 2 / 2 | 104 | $4.02 |
| 52232799598 | control | lower productivity from week 48 | higher_labor | 2 / 2 | 104 | $3.60 |
| 52214197262 | direct | lower productivity from week 48 | higher_labor | 2 / 2 | 104 | $8.91 |
| 52224252614 | constitution | lower productivity from week 48 | higher_labor | 3 / 3 | 104 | $2.27 |
| 52237869059 | control | lower productivity from week 48 | higher_labor | 3 / 3 | 104 | $1.93 |
| 52226794285 | direct | lower productivity from week 48 | higher_labor | 3 / 3 | 104 | $9.06 |

`retest-<id>` folders hold free re-tests of a run's saved code on other futures.
`SUMMARY.md` compares the arms over the three pasts.

`KNOWLEDGE-EXPERIMENT.md` reports the 20 takeover-only runs of the simulation-knowledge
experiment, saved as `52340397953-<cell>-p<past>` with their re-test 52347598636.
