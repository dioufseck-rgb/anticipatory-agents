# Anticipatory agents v0.18

Date: 3 December 2026.

This release extends the completed v0.17 follow-ups with the expanded evidence,
ablation and stochastic-cue programme. Start with `FINDINGS-v0.18.md` or the
self-contained `results/v018/navigation-v0.18-report.html`. The report includes
the findings, figures, all assigned episode tables, every submitted response,
the evolving explicit maps, frozen protocols and reviews.

## Scope

| Study | New live contexts | Deterministic rollouts |
|---|---:|---:|
| Gap-9 mechanism and eight projector variants | 0 | 768 |
| Six-level evidence ladder, stake-blind pre-disclosure forecasts | 24 | 0 |
| Invitation and explicit-model/planning-channel ablation | 12 | 0 |
| Positive-case declaration study | 3 | 0 |
| Stochastic A/B food cue | 30 | 0 |
| Total | 69 | 768 |

Each live episode has its own fresh conversational context, opaque session
directory and public-only access instructions. Every decision is selected by
the live controller. The runner neither chooses future actions nor replaces
unsuccessful contexts. Every assignment, response attempt, rejection, terminal
outcome and missing qualifying measure is retained. Context separation is the
cooperative public-only experimental contract, not a claim of an operating-system
security boundary. Re-execution of retained responses is exact replay, not fresh
LLM inference or an additional statistical sample.

The entire preceding v0.17 archive is preserved byte for byte. Its root README,
findings, validation and manifest are retained under `docs/V017_ROOT_*`; all
other preceding files remain at their original relative paths. The v0.17
studies do not substitute for any newly assigned v0.18 context.

## Design decisions that affect interpretation

- The inherited sensor radius is two. With the focal depot eight moves beyond
  the launch depot, its first sensor-entry cell is six moves beyond launch.
  The usual retreat frontier is four moves beyond launch. These are distinct.
- The engine stops an approaching batch at its first qualifying public return
  boundary, strictly east of launch, and records the already submitted forecast
  before disclosing S=3. No v0.17 acquisition guard or extra free quote is used.
- The pre/post pair spans a paid physical batch and can add observations.
  Probability shifts retain both the evidence difference and physical changes;
  they are not isolated causal effects of stake disclosure.
- Scored ladder/cue stops earn zero only when a return to observed food and EAT
  is affordable. Unsafe abandonment scores −S. The unscored gap-9 studies retain
  their original stop semantics.
- Arm P removes the explicit food-model interface and its searched-route
  assistance together. It retains geometry, raw receipts, reserve and literal
  commands. The historical prompted baseline is not a concurrent randomized
  control.
- Cue outcomes are independently drawn from fixed, hidden marker rates with
  all assigned seeds frozen before materialization. The ten introductory
  stations contain five A and five B markers. Guaranteed lower-corridor and
  launch depots are not included as station samples.
- Both pooled and conditional references use the same observations available
  to the live controller at its forecast. Hidden knowledge of equal/unequal
  true rates is never used to choose a supposedly correct estimator.
- The explicit maps are inspectable artifacts and receipt memories. They do
  not expose private neural activations. Geometry is supplied.

The complete design is in `docs/V018_STUDY_PLAN.md`; each study has its own
prospective protocol and source freeze.

## Evidence layout

`runs/v018/{ladder,ablation,declarations,cue}/study.json` lists all assignments.
`runs/v018/launch_ledger.json` records the fresh-context launches and completion
accounting. Each `runs/v018/session-*` directory retains initial and final
native states, controller instructions, current public files, controller-owned
response files, and every request/response/result transaction.

`results/v018/navigation-v0.18-{study}.json` contains the full frozen-collector
output, including every assignment, exact replay result, physical ledger,
public packets, observations, model histories, plans and retrospective
evaluation. Matching episode/decision CSVs provide tidy tables. Portable
individual records are under `results/v018/episodes/`.

`results/v018/navigation-v0.18-forecast-ledger.csv` flattens every one of the
54 ladder/cue assignments into a single forecast, choice and score table. Missing
qualifying records remain rows with blank fields. Generating-rate errors exist
only for the stochastic cue worlds. The ladder's constructed regular/dead-end
outcomes are not a sample from its introductory station-frequency model and
must not be pooled with the cue cohort to claim calibration.

`results/v018/variants/` contains all 768 deterministic rows, point predictions,
contrasts, the three matched historical live boundaries, and compressed full
native records with compressed and uncompressed digests. The factorial rules
are labelled post hoc relative to the historical recordings; their definitions
were fixed before their new outcomes were run.

`results/v018/coding/` contains prospective statement packets with evaluation
labels withheld, identity mappings and post-hoc coder records. The combined semantic analysis is
`results/v018/navigation-v0.18-semantic-coding.json`. Frozen uncoded candidates
remain unchanged. Additional descriptive contrasts appear separately in
`navigation-v0.18-posthoc-analysis.json`.

## Verification and reproduction

Use Python 3.12 or a compatible Python 3 installation. The native experiments
and retained-action replay use the standard library. Figure rebuilding also
requires NumPy and Matplotlib. The self-contained HTML report has no external
network dependencies.

From the extracted project root:

```bash
python3 -m studies.navigation_v018 verify --study ladder
python3 -m studies.navigation_v018 verify --study ablation
python3 -m studies.navigation_v018 verify --study declarations
python3 -m studies.navigation_v018 verify --study cue
python3 scripts/run_navigation_v018_variants.py verify
python3 -m unittest discover -s tests -p '*navigation*.py' -q
python3 scripts/validate_navigation_v018_release.py
```

To replay a particular retained episode, use its exact session path from the
study manifest:

```bash
python3 -m studies.navigation_v018 replay --session runs/v018/SESSION_FROM_MANIFEST
```

Collectors and audits re-execute retained responses without choosing new actions:

```bash
python3 scripts/report_navigation_v018.py --study ladder
python3 scripts/report_navigation_v018.py --study ablation
python3 scripts/report_navigation_v018.py --study declarations
python3 scripts/report_navigation_v018.py --study cue
python3 scripts/audit_navigation_v018_disclosure.py
```

Regenerating an output updates its generation timestamp and therefore changes
the release manifest. Run these commands on a separate working copy when the
goal is to keep the delivered archive hash unchanged. Never refreeze existing
studies or overwrite original live sessions. The variant outcome runner refuses
to overwrite retained results; supply a separate explicit output directory for
a separately labelled deterministic reproduction.

The release packager tests a relocated extracted candidate, verifies every
manifest byte, replays all 127 retained v0.15–v0.18 live recordings, and compares
all 7,858 preceding archive files. Its final payload may differ from the tested
candidate only in generated manifest, validation and portability metadata.
The external release receipt holds the final ZIP digest; that digest is not
claimed as a self-referential value inside the ZIP.

## Boundaries of the evidence

The studies have four contexts per ladder level, three per ablation cell and
six stochastic forecasts per hidden rate pair. Counts and paired descriptive
losses do not establish broad reliability or a calibrated uncertainty curve.
The known rates permit retrospective scoring, but the controllers receive
neither those rates nor an instructed probability estimator. Statement coding
is post hoc and distinguishes selecting a marker-based model from discovering
evidence that the marker rates differ.

Unknown geometry, changing movement costs, an explicit world clock, the DEVS
runtime and a two-agent ledger remain deferred.
