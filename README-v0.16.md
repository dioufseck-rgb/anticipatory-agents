# Anticipatory agents — v0.16

Anticipation, observation timing and consequential bets in resource-constrained navigation. This release implements Steps 1–5 of the 3 December 2026 plan: a descriptive audit of all 37 v0.15 decisions; two public recurrence baselines; a 672-rollout gap-by-fee sweep; six fresh gap-9 live episodes; and thirty fresh evidence-by-stakes episodes with matched dead ends. Optional Step 6 was not run.

## Start here

- `FINDINGS-v0.16.md`: findings organized by the three study purposes, exact counts and interpretation limits.
- `results/v016/navigation-v0.16-report.html`: self-contained report with all result tables, submitted stakes decisions, frozen protocols, figures, and a replay of all forty retained v0.15/v0.16 live episodes. Open in a browser; no server or network is required.
- `docs/V016_SHORT_BATCH_AUDIT.md`: complete 37-row post hoc audit and every short-batch reason.
- `VALIDATION.json` and `MANIFEST.json`: release verification and file inventory, distinct from the prospective source freezes.

The replay displays explicit owned food claims and their changes through experience, pending sensor evidence, prepared routes, and reserve. It does not expose private language-model activations. Geometry is supplied; food is hidden outside the sensor and may be projected. Hidden-truth overlays are retrospective only.

## What changed

`projector_commit` generalizes food after observing it at two station landmarks and treats later station food as certain for planning. `projector_look` uses the same rule and returns control at the next predicted depot's first sensor-entry cell. Both learn from public packets, withdraw refuted predictions, and use the existing observed-resource policy for bootstrap/fallback. They run through the same native physical engine as previous controls.

The new `navigation-stakes` adapter retains the v0.15 resource physics and adds declared scoring and prospectively evaluated risk declarations. Under the user-approved rule, a stop earns zero only if a public certificate establishes affordable return to previously observed food, including fees and EAT. An unsafe stop is accepted as terminal stranding and scores −S. Goal scores +1. Time/cycle exhaustion also receives the stranded payoff while retaining its specific termination reason. The old v0.15 and gap-9 stop rules remain unchanged.

The stakes worlds separate a safe look (gap 6) from unavoidable commitment before first disclosure (gap 8). Dead-end infeasibility has both an analytic energy lower bound and an independent exhaustive physical search. Strong and broken evidence, stakes S=1 or S=9, and the hidden twin outcome are crossed prospectively. Every live episode and attempt is retained. Controllers receive only their own public files, in separate fresh contexts; this access boundary is cooperative rather than OS-enforced.

## Reproduce from the extracted project directory

Core study and replay code use Python's standard library. Figure generation also uses Matplotlib. The recorded environment uses Python 3.12 and Node 24.22.3 for presentation checks. Reading the release requires neither plotting nor new LLM inference.

```bash
python3 -m unittest discover -s tests -p '*navigation*.py' -q
python3 -m studies.navigation_v015 verify
python3 scripts/run_navigation_v016_baselines.py verify
python3 -m studies.navigation_v016 verify --study gap9
python3 -m studies.navigation_v016 verify --study stakes
```

Regenerate the verified live aggregates and descriptive audit from retained submissions:

```bash
python3 scripts/audit_navigation_v016.py
python3 scripts/report_navigation_v016_gap9.py
python3 scripts/report_navigation_v016_stakes.py
```

These collectors replay every registered session, verify its source/instruction identity, compare exact retained packets/results/final state, and check native energy invariants. They do not select new controller actions. An individual episode can also be replayed:

```bash
python3 -m studies.navigation_v016 replay --session runs/v016/gap9/session-911991feb3
python3 -m studies.navigation_v016 replay --session runs/v016/stakes/session-911de7b41c
```

Regenerate figures and reports after the collectors:

```bash
python3 scripts/plot_navigation_v016.py
python3 scripts/build_navigation_v016_inline.py --output results/v016/replay-fragment.html
node validation/check_navigation_v016_inline.cjs results/v016/replay-fragment.html
python3 scripts/build_navigation_v016_report.py
python3 scripts/check_navigation_v016_report.py --inline results/v016/replay-fragment.html
```

The inline builder creates conversation-renderer content; the standalone report includes its own styling. The presentation checker executes controls over every recorded frame, truth-overlay state and tested width in a minimal DOM. It is not a browser screenshot or a font-layout verification.

The deterministic controls are reproducible without any LLM calls:

```bash
python3 scripts/run_navigation_v016_baselines.py run
python3 scripts/summarize_navigation_v016_baselines.py
python3 scripts/run_navigation_v016_stakes.py
```

The frozen deterministic exporter used `ticks` where the native field is `elapsed_ticks`; the separate postrun summarizer corrects the CSV export. Original blank-column CSVs remain in `results/v016/initial_exports/`. Native JSON and policy outcomes were unaffected. Rerunning a deterministic generator changes its generation timestamp; original results and hashes are supplied in the release.

Do not reinitialize or overwrite the recorded live populations. A new replication needs a separate study identity, a new freeze and fresh contexts. A post-freeze physical or evaluator change also requires a new study identity. The retained native code, public instructions and frozen evaluators have not been altered after their first live decision.

## Evidence map

| Location | Contents |
|---|---|
| `experiments/navigation_v016_deterministic_freeze.json` | Predictions, policy implementation and tests frozen before deterministic outcomes |
| `experiments/navigation_v016_gap9_freeze.json` | Six-episode live protocol and implementation freeze |
| `experiments/navigation_v016_stakes_freeze.json` | Thirty-episode live protocol, scoring, public predicates, evaluator, worlds and tests |
| `runs/v016/gap9/study.json` and `runs/v016/stakes/study.json` | Entire registered populations and opaque session mappings |
| `runs/v016/*/session-*/responses/` | Every chosen live response |
| `runs/v016/*/session-*/transcript/` | Exact requests, submitted bytes and native results, including any rejected attempts |
| `runs/v016/*/session-*/public/` | Instructions, packets, observations, owned models and plans |
| `runs/v016/*/session-*/private/` | Initial/final native state, hidden truth and evaluator output; never controller inputs |
| `results/v016/navigation-v0.16-projectors.json` | 32 ladder outcomes and retained prospective predictions; eight matched-fixture rows are a subset |
| `results/v016/navigation-v0.16-fee-gap.json` | 672 rollouts, 96 grid cells, separation boundary and coverage |
| `results/v016/navigation-v0.16-gap9.json` | Six complete replayed episodes and boundary/approach measurements |
| `results/v016/navigation-v0.16-stakes.json` | Thirty complete replayed episodes, prospective risk records, frozen evaluations and twin checks |
| `results/v016/navigation-v0.16-stakes-baselines.json` | All eleven controls on all ten new scored cells: 110 rollouts and construction certificates |
| `results/v016/navigation-v0.16-stakes-baseline-states.json` | Full native states for the 110 scored control runs |
| `results/v016/navigation-v0.16-projector-traces.json` | Fourteen full deterministic verification traces |
| `docs/V016_*` | Detailed methods, results, protocol and independent reviews |
| `validation/v016-*` | Postrun verification receipts and presentation checks |

## Preserved history

All original v0.15 source files, recordings, protocols and versioned reports are retained. Its root README, findings, manifest and validation are copied under `docs/V015_ROOT_*` before the four release-level entry files are updated. v0.14 and earlier history already included in v0.15 also remains available. The release inventory records exact paths and SHA256 values.

## Scope

The studies establish finite behavioral comparisons in simple deterministic territories. They do not establish general navigation skill, calibrated probability estimates, a universal advantage for LLMs, spontaneous discovery without prompting, or a literal model of wall-clock computation cost. The live instructions still invite pattern construction, and the optional instruction ablation is not part of this release. See the findings for the distinction between immediate batch survival, safe retreat and eventual goal probability.
