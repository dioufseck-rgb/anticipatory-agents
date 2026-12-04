# Anticipatory agents

Inspectable experiments in which an agent builds explicit claims about a world, plans against those claims and its remaining energy, executes a batch of actions, and updates its model from returned observations.

**Current study: v0.19 — experience changes the route.** At a symmetric fork, all **12 fresh controller contexts** first chose the branch marked by the historically stronger food cue; all 12 reached the goal. Reversing the supplied history reversed the route choice on the same layout. A simple cue-count projector also solved all four worlds, so goal success does not establish an advantage over that rule. See the [complete findings](FINDINGS-v0.19.md).

## Draft v0.20 build

**v0.20 — a route choice that needs two owned models** adds a fork where the controller must combine its food forecast with its own movement-cost model. Fourteen engineered worlds vary the rough arm, its cost, and whether that cost is already adopted, recorded in receipts, or still untested. The prospective population contains 28 fresh controller contexts.

This is an **unfrozen draft build; no live v0.20 decisions have been collected**. It includes the world construction, bridge adapter, seven deterministic baselines, prospective baseline predictions, study driver, and tests. Read the [draft protocol](docs/V020_TWOMODEL_PROTOCOL.md) and [build notes](docs/V020_BUILD_NOTES.md). The evaluator and collector, public-surface preflight audits, independent design review, and prospective freeze remain pre-live work.

```bash
# Verify the uploaded v0.20 build.
python -m unittest discover -s tests -p 'test_navigation_v020*.py'

# Reproduce the deterministic baseline comparison.
python -m studies.navigation_v020_baselines --output /tmp/v020-baselines.json
```

## Watch planning and execution

[![Paired replay: the same fork, different histories, different routes](results/v019/paired-replay/navigation-v0.19-paired-replay-poster.png)](results/v019/paired-replay/navigation-v0.19-paired-replay.mp4)

**[Play or download the 74-second paired replay](results/v019/paired-replay/navigation-v0.19-paired-replay.mp4)** · **[Self-contained HTML report](reports/anticipatory-agents-v0.19-report.html)** — download the HTML and open it locally.

The pair was selected in the frozen protocol before the live decisions. The film shows recorded probability reports, owned map claims, installed plans, energy use, execution, sensor sampling, receipt delivery and later model adoption. These are exposed software records, not a visualization of hidden language-model representations.

The chronology matters: all 12 controllers made their first turn **before** installing an explicit focal food projection. They installed that projection and a native searched continuation later. The first-turn comparison is evidence-sensitive behavior; it is not evidence that the explicit model channel caused that first choice. This timing comparison is labeled post hoc in the findings.

## What the study changes

The earlier corridor largely fixed the direction of travel. v0.19 offers two symmetric branches with matched known geometry, starting reserve and immediate sensor view. Before live control, a scripted safe tour returns ten station outcomes: five stations of each public marker type, A and B. The stronger cue carries food at 5/5 stations; the weaker cue at 1/5. Both histories contain six food-bearing stations in total.

| History favors | Upper marker | Lower marker | First choices | Goals |
| --- | --- | --- | --- | --- |
| A | A | B | 3 upper | 3/3 |
| A | B | A | 3 lower | 3/3 |
| B | A | B | 3 lower | 3/3 |
| B | B | A | 3 upper | 3/3 |

Each live episode used 16 physical commands and four paid decision cycles. All 12 saved native replays match exactly. The deterministic cue-count projector and full-information reference each reached all four goals; fixed upper/lower policies each stranded in two worlds, while the observed-food-only policy safely stopped in all four. Results and denominators are retained in the [context table](results/v019/navigation-v0.19-contexts.csv) and [release summary](results/v019/navigation-v0.19-release-summary.json).

This is an **engineered fork diagnostic**. Geometry and marker types are supplied, evidence acquisition is scripted, and focal food is deliberately aligned with the stronger historical cue. Four engineered worlds with three contexts each are not twelve independent territory samples. The study does not establish stochastic calibration, unknown-map construction, autonomous exploration or superiority over the count rule. It also does not distinguish counting from every simpler history-dependent shortcut.

## Reproduce the retained study

Run these commands from the repository root. Core verification, navigation tests, native replay and evidence reconstruction use Python's standard library; the release was checked with Python 3.12. No API key, model service or fresh LLM inference is needed.

```bash
# Restore one losslessly compressed frozen fixture (offline, standard library).
python scripts/restore_v019_fixture.py

# Verify the retained prospective source freeze.
python -m studies.navigation_v019 verify

# Run the focused v0.19 test modules.
python -m unittest discover -s tests -p 'test_navigation_v019*.py'

# Run the complete navigation suite, including the draft v0.20 tests.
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

This repository is a selected checkout of the completed v0.19 release. It retains the source, protocols, exact frozen dependency files (with one losslessly compressed fixture restored by the first quickstart command), every v0.19 raw session, compact outputs and final replay. Bulk historical run/output directories and the regenerable v0.19 evidence export are omitted. The [publication notes](docs/GITHUB_PUBLICATION.md) describe the selection and its verification.

The complete release ZIP is preserved separately and includes the full inherited v0.18 archive. Statements in the archived version READMEs and findings about preserving that complete history describe the full ZIP, not this selected Git checkout. The historical release-building helpers also expect external archive inputs; they are distinct from the self-contained v0.19 verification, replay and collector commands above.

The retained study is complete. A fresh live study requires a new prospective protocol and separate run population; do not reinitialize or replace these recorded sessions.
