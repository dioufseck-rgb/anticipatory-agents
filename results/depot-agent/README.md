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

`retest-<id>` folders hold free re-tests of a run's saved code on other futures.
