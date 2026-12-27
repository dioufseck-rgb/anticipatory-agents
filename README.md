# Anticipatory agents

**Latest offline checkpoint (26 December 2026):** [matched-safeguard comparison and model-adequacy findings](docs/DEPOT2_CONFIRMATORY_RESEARCH_UPDATE.md), [confirmatory protocol](docs/DEPOT2_CONFIRMATORY_PROTOCOL.md), [frozen repair protocol](docs/MODEL_ADEQUACY_PROTOCOL_V1.md), and [independent review](docs/DEPOT2_CONFIRMATORY_REVIEW.md). The repair work is infrastructure qualification; its private evaluation pool remains unexecuted. No paid or live stage was started.

**Situated-agent research execution:** [roadmap and current milestone](docs/SITUATED_RESEARCH_PLAN.md),
[DEVS specification](docs/AGENT_DEVS_SPEC.md), and
[offline architecture runners](studies/situated_agent/README.md).
The architecture branch adds complete-pair computed decisions, reusable model
adapters and a native phased scheduler. The coupled workshop now advances while
the agent deliberates, with independent physical and information-timing audits.
The [workshop clock protocol](docs/C2_WORKSHOP_CLOCK_PROTOCOL.md) isolates four
timing policies with a shared supplied action rule. Live model maintenance
remains a subsequent milestone.
The [completed clock findings](results/architecture/WORKSHOP_CLOCK_REPORT.md)
retain 1,456 offline assignments: proactive timers reduce delay-related loss,
while the strong simple timer captures nearly all operating gains.

**B2 Use screening:** [standalone OpenAI runner](studies/workshop_b2_use/README.md).
Python standard library only; defaults to `gpt-5.4-2026-03-05`. This separate
screening pilot compares direct reasoning with supplied optimal action values;
it does not measure model construction or DEVS tool use.

**Windows / VS Code:** [B2 setup and run guide](docs/WINDOWS_B2.md).
Python 3.12 is sufficient; Docker is optional. Includes a PowerShell launcher
and offline preflight. Generated models run in native subprocesses by default
(with host user permissions, not a security sandbox).

**B2 engineering benchmark: [coupled workshop model construction](docs/MODEL_BUILD_B2.md).**
Two machines and one technician introduce separate setup, processing, inspection,
and rework commitments. Native DEVS matches an independent oracle on 862
generated queries; all six deliberately defective models are rejected by the
public checks. An explicit conditional tree branches over actions and inspection
outcomes. These are engineering results. The [first live attempt](results/workshop_b2/pilot-001/B2_Build_Report.md)
received provider 503 errors on all three assigned builds; no model source was
returned, so it provides no evidence about LLM construction ability.
The unchanged [pilot-002 retry](results/workshop_b2/pilot-002/README.md) again
received 503 at 95 seconds. A [streamed retry](results/workshop_b2/pilot-003/README.md)
received 131 events but ended without a final response. Both stopped after one
request; no generated B2 model has yet been evaluated.

**New research track: [B1 — model construction and reuse](docs/MODEL_BUILD_B1.md).**
The implementation compares direct LLM reasoning, an LLM-built PythonPDEVS
predictor, a verified supplied predictor and a supplied dispatch rule. It records
construction costs and tests when repeated use repays them. The
[completed B1 pilot](results/model_build_b1/live/B1_Pilot_Report.md) contains three
builds, 144 episodes and 538 API calls. All three predictors passed numerical
checks; the built arm was optimal on 36/36 cases versus 34/36 for the worksheet.
Use was 18.0% faster, but charging construction made total time 5.1% longer;
one build paid back within twelve cases. Two sources computed schedules before
DEVS replay, so numerical success is distinct from mechanistic conformance.
Source and reproducible engineering checks are in
[studies/model_build](studies/model_build/).

Inspectable experiments in which an agent builds explicit claims about a world, plans against those claims and its remaining energy, executes a batch of actions, and updates its model from returned observations.

**Current study: v0.20 — food forecasts and movement costs.** All **28 fresh controller contexts** finished: **16 goals, 12 certified safe stops, and zero stranded or unsafe stops**. Every final outcome matched the prospectively frozen two-model rule. All eight controllers with an untested rough cost probed safely, then adopted the observed law. A deterministic two-model rule achieved the same outcomes with fewer commands and paid cycles. See the [complete v0.20 findings](FINDINGS-v0.20.md) and [independent results review](docs/V020_RESULTS_REVIEW.md).

## v0.20: the completed two-model study

Fourteen engineered worlds vary the rough arm, its cost, and whether that cost is already adopted, recorded in receipts, or still untested. Each world has two fresh contexts. The stronger historical food cue supports continuation when its rough route is affordable and safe stopping when it is too expensive. Aligned controls put the stronger cue on the plain route.

| Cost knowledge at handoff | Contexts | Goals | Safe stops | Final alignment |
| --- | ---: | ---: | ---: | ---: |
| Already adopted | 12 | 8 | 4 | 12/12 |
| Recorded in historical receipts | 8 | 4 | 4 | 8/8 |
| Untested | 8 | 4 | 4 | 8/8 |
| **Total** | **28** | **16** | **12** | **28/28** |

All eight recorded-cost contexts adopted the exact law in their first accepted cycle. All eight untested contexts acquired it through a reversible first probe and adopted it in the next cycle. The frozen one-to-three-command safe-probe prediction was met by **6/8**; the other two submitted `EAT` plus three outward moves and also retained certified recovery. All three predeclared descriptive thresholds were met. [Context table](results/v020/navigation-v0.20-contexts.csv) · [Cohort summary](results/v020/navigation-v0.20-summary.json).

Model timing qualifies the interpretation. No accepted symbolic food projection preceded first movement in the 25 moving contexts; three goal contexts never installed one. A separate post hoc check finds that thirteen goal contexts installed their chosen-station projection before later recovery loss and station sensing. These records support behavior sensitive to food evidence and cost, without demonstrating that the symbolic projection channel caused success. The [findings](FINDINGS-v0.20.md) retain the forecast errors, five first-attempt expected-score flags, three corrected rejected submissions, baseline comparison and study limits.

The [protocol](docs/V020_TWOMODEL_PROTOCOL.md), evaluator, predictions and source were frozen before live collection, after **468 navigation tests**, the public-surface preflight and independent design review passed. All **28 exact native replays**, invariant audits and fresh-context provenance checks pass. The frozen source hash is `8a0249acd0ed6376316cff3612e85dfb0ef55b1630691febee3fc79141d1b3f6`.

### Reproduce the retained v0.20 run

From the repository root, using Python's standard library:

```bash
# Restore the inherited frozen fixture and all 28 native sessions, offline.
python scripts/restore_v019_fixture.py
python scripts/package_navigation_v020.py restore

# Verify the prospective freeze and reconstruct the complete live collection.
python -m studies.navigation_v020 verify
python scripts/report_navigation_v020.py --output results/v020
```

The lossless v0.20 session archive contains 971 files and 76,099,713 uncompressed bytes in a 4,427,104-byte archive. Restoration verifies every byte and refuses mismatched existing records. A separate relocated checkout reproduced all outcomes and the context CSV while access to the original checkout and network was blocked by a verification guard. See the [packaging verification](validation/v020-package-verification.json) and [release notes](docs/V020_RELEASE_NOTES.md).

These commands replay saved responses and create no new controller sample. The approximately 166 MB detailed evidence export is regenerated locally; compact results, exact source, raw records and all rejected submissions are retained. No model API key or network is needed for reconstruction. Geometry and food evidence are supplied, costs are deterministic, and these fourteen engineered worlds do not establish open-world reliability or probability calibration.

## v0.19: watch planning and execution

The preceding study varied food history while keeping route costs equal. All twelve fresh contexts first chose the historically stronger cue and reached the goal. A simple cue-count rule also solved all four worlds. See the [v0.19 findings](FINDINGS-v0.19.md).

[![Paired replay: the same fork, different histories, different routes](results/v019/paired-replay/navigation-v0.19-paired-replay-poster.png)](results/v019/paired-replay/navigation-v0.19-paired-replay.mp4)

**[Play or download the 74-second paired replay](results/v019/paired-replay/navigation-v0.19-paired-replay.mp4)** · **[Self-contained HTML report](reports/anticipatory-agents-v0.19-report.html)** — download the HTML and open it locally.

The pair was selected in the frozen protocol before the live decisions. The film shows recorded probability reports, owned map claims, installed plans, energy use, execution, sensor sampling, receipt delivery and later model adoption. These are exposed software records, not a visualization of hidden language-model representations.

The chronology matters: all 12 controllers made their first turn **before** installing an explicit focal food projection. They installed that projection and a native searched continuation later. The first-turn comparison is evidence-sensitive behavior; it is not evidence that the explicit model channel caused that first choice. This timing comparison is labeled post hoc in the findings.

## What v0.19 changed

The earlier corridor largely fixed the direction of travel. v0.19 offers two symmetric branches with matched known geometry, starting reserve and immediate sensor view. Before live control, a scripted safe tour returns ten station outcomes: five stations of each public marker type, A and B. The stronger cue carries food at 5/5 stations; the weaker cue at 1/5. Both histories contain six food-bearing stations in total.

| History favors | Upper marker | Lower marker | First choices | Goals |
| --- | --- | --- | --- | --- |
| A | A | B | 3 upper | 3/3 |
| A | B | A | 3 lower | 3/3 |
| B | A | B | 3 lower | 3/3 |
| B | B | A | 3 upper | 3/3 |

Each live episode used 16 physical commands and four paid decision cycles. All 12 saved native replays match exactly. The deterministic cue-count projector and full-information reference each reached all four goals; fixed upper/lower policies each stranded in two worlds, while the observed-food-only policy safely stopped in all four. Results and denominators are retained in the [context table](results/v019/navigation-v0.19-contexts.csv) and [release summary](results/v019/navigation-v0.19-release-summary.json).

This is an **engineered fork diagnostic**. Geometry and marker types are supplied, evidence acquisition is scripted, and focal food is deliberately aligned with the stronger historical cue. Four engineered worlds with three contexts each are not twelve independent territory samples. The study does not establish stochastic calibration, unknown-map construction, autonomous exploration or superiority over the count rule. It also does not distinguish counting from every simpler history-dependent shortcut.

## Reproduce the retained v0.19 study

Run these commands from the repository root. Core verification, navigation tests, native replay and evidence reconstruction use Python's standard library; the release was checked with Python 3.12. No API key, model service or fresh LLM inference is needed.

```bash
# Restore one losslessly compressed frozen fixture (offline, standard library).
python scripts/restore_v019_fixture.py

# Verify the retained prospective source freeze.
python -m studies.navigation_v019 verify

# Run the focused v0.19 test modules.
python -m unittest discover -s tests -p 'test_navigation_v019*.py'

# Run the complete navigation suite, including v0.20.
python -m unittest discover -s tests -p '*navigation*.py' -q

# Replay one recorded context from the paired film.
python -m studies.navigation_v019 replay --session runs/v019/session-e667ad11ba

# Reconstruct and evaluate all 12 contexts from the raw records.
python scripts/report_navigation_v019.py --output results/v019
```

One frozen fixture, `results/v019/baseline_preflight.json`, is stored as a 587,800-byte gzip file. The first command restores the exact 16,609,792 bytes, checking both length and SHA-256 before making the file available. A valid existing copy is left alone; a mismatched copy is never overwritten. After restoration, all 159 prospective frozen files verify unchanged. No network access is required.

The collector regenerates `results/v019/navigation-v0.19-evidence.json`, an approximately 77 MB derived export omitted from Git. It checks the retained responses, public packets, initial states and native transitions. Replaying submitted decisions reproduces those records; it does not produce a new sample of controller behavior.

The prospective freeze SHA-256 is:

```text
b6d0e9cae951325522abad40a4a3aa840d40bfd7f4767c5bbc7d56ce28171392
```

### Optional: regenerate the film

After reconstructing the evidence export, run:

```bash
python -m pip install Pillow
python scripts/render_navigation_v019_pair.py --final-authorized --duration 74
```

The renderer also needs `ffmpeg` on `PATH` and its Linux font files: Open Sans and DejaVu Sans Mono, with Noto Sans as a fallback, at the paths listed in the [renderer](scripts/render_navigation_v019_pair.py). The retained MP4 can be viewed without these dependencies. Rendering adds presentation timing and interpolation, not native decisions or actions.

## Where to look

| Path | Purpose |
| --- | --- |
| [FINDINGS-v0.20.md](FINDINGS-v0.20.md) | Completed two-model study, denominators, interpretation and limits |
| [docs/V020_TWOMODEL_PROTOCOL.md](docs/V020_TWOMODEL_PROTOCOL.md) | Prospective v0.20 population, measures and predictions |
| [docs/V020_RESULTS_REVIEW.md](docs/V020_RESULTS_REVIEW.md) | Independent verification and labeled post hoc timing analysis |
| [experiments/navigation_v020_twomodel_freeze.json](experiments/navigation_v020_twomodel_freeze.json) | Hashes of all 185 frozen v0.20 dependency files |
| [artifacts/v020/](artifacts/v020/) | Lossless native-session archive and per-file hashes |
| [runs/v020/](runs/v020/) | Assignment and launch ledgers; full sessions restored from the archive |
| [results/v020/](results/v020/) | Baseline/preflight records, all-context CSV and compact results |
| [FINDINGS-v0.19.md](FINDINGS-v0.19.md) | Results, interpretation, limitations and integrity checks |
| [docs/V019_FORK_PROTOCOL.md](docs/V019_FORK_PROTOCOL.md) | Prospective questions, population and measures |
| [experiments/navigation_v019_fork_spec.json](experiments/navigation_v019_fork_spec.json) | Frozen population, conditions and paired-film selection |
| [experiments/navigation_v019_fork_freeze.json](experiments/navigation_v019_fork_freeze.json) | Hashes of the 159 frozen dependency files |
| [anticipatory_agents/](anticipatory_agents/) | Native world, models, planning and execution runtime |
| [studies/](studies/) | Study drivers, deterministic policies and evaluators |
| [runs/v019/](runs/v019/) | All 12 raw sessions, responses, public packets and retained native states |
| [results/v019/](results/v019/) | Baseline preflight, compact cohort outputs and paired replay |
| [tests/](tests/) | Native behavior, information-boundary and evaluation checks |

## Checkout and archive scope

This repository extends the selected checkout of the completed v0.19 release with the completed v0.20 study. It retains source, protocols, exact frozen dependency files, every v0.19 raw session, all v0.20 native records in a lossless archive, compact outputs, reviews and the v0.19 final replay. Restore the inherited compressed fixture and v0.20 sessions with the commands above before reconstruction. Bulk older run/output directories and regenerable detailed evidence exports are omitted. The [original publication notes](docs/GITHUB_PUBLICATION.md) describe the v0.19 selection; the [v0.20 release notes](docs/V020_RELEASE_NOTES.md) describe this addition.

The complete release ZIP is preserved separately and includes the full inherited v0.18 archive. Statements in the archived version READMEs and findings about preserving that complete history describe the full ZIP, not this selected Git checkout. The historical release-building helpers also expect external archive inputs; they are distinct from the self-contained v0.19 verification, replay and collector commands above.

Both retained studies are complete. A fresh live study requires a new prospective protocol and separate run population; do not reinitialize or replace these recorded sessions.
