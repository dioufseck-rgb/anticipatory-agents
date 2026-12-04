# v0.21 offline archive, replay, and figure tools

These helpers preserve terminal sessions, evaluate retained evidence, and render
a descriptive figure. They do not launch controllers or independently rerun
repository tests. Run the commands from the project root with its Python modules
available. Figure rendering additionally requires Matplotlib.

All paths below are placeholders. Supply your own records and choose output
directories separate from the input sessions. A source-only distribution includes
the helpers and synthetic fixtures; it does not include the evidence required to
evaluate a collection. Generated archives, reports, viewers, and figures contain
information from their supplied inputs. The tools do not redact or publish them.

## Archive terminal sessions

```bash
python -B -m studies.steward_archive \
  --project /path/to/project \
  --runs-root /path/to/project/runs/example \
  --positions 1 2 \
  --output /path/to/exports/sessions.tar.gz
```

`--runs-root`, one or more integer `--positions`, and `--output` are required.
`--project` defaults to the project root containing the module. Sessions must be
below that project and use the layout
`<runs-root>/<arm>/task-<two-digit-position>`, for each of `amnesic`, `notes`, and
`two_models`. Every selected session must have cached phase `done` or `void`.

The command creates a gzip-compressed tar archive containing the selected session
files and `ARCHIVE_INDEX.json`. The index records session identities, regular-file
sizes and SHA-256 values, and symbolic-link targets. The utility checks the
embedded index and archived content before finalizing the file, and checks that
regular-file source content has not changed during archiving. Standard output is
a JSON summary with the archive path, digest, byte count, file count, session
identities, and verification status. An existing output archive is refused.

Archiving validates preservation, not journal transitions or scientific results.
There is no extraction CLI in this helper. Restore into a fresh directory with a
safe tar extraction policy, reject paths or links escaping that directory, and
verify restored content against the index before replay. Retain the matching
frozen implementation separately.

## Evaluate retained sessions

```bash
python -B -m studies.steward_feasibility_report \
  --freeze /path/to/project/inputs/freeze.json \
  --runs-root /path/to/project/runs/example \
  --output-dir /path/to/outputs/evaluation
```

All three arguments are required. The full evaluator needs the unchanged frozen
implementation, the freeze and its referenced project-relative artifacts, task
prompts, qualification records, and the expected session collection. A session
archive alone is insufficient for this complete evaluation.

The output directory receives:

| File | Contents |
|---|---|
| `evaluation.json` | Per-session checks, replay evidence, outcomes, declarations, memory history, descriptive summaries, and explicit failures. |
| `normalized_analysis_input.json` | Descriptive season-level records with the implemented work horizon and missingness preserved. |
| `report.md` | Human-readable evaluation and limitations. |
| `replay.html` | Self-contained offline viewer with embedded evaluation data, filters, and expandable evidence. |

The command prints a JSON status summary. Exit status is `0` when the feasibility
gate passes and `1` when it fails; input or runtime errors can also terminate the
command. Inspect the named failed checks rather than treating the existence of
output files as a passing result. Existing report filenames in the output
directory are replaced.

### What replay establishes

The evaluator calls `studies.repo_v021_feasibility2.replay_session` to reconstruct
state from initial records and journals, checking the configuration, frozen
sources, hash chain, transitions, and effects. It compares reconstructed state,
score, and exported memory with retained records and checks predecessor memory
bindings. Rejected submissions are revalidated against their exact prestates.

`anticipatory_agents.steward_replay.verify_world_replay` reproduces non-execution
broker observations and edits in temporary trees. It verifies retained receipt
and request/context digests, reconstructed fixed public and trusted grading
trees, and the final candidate tree. **RUN and grading outcomes are consumed from
retained execution receipts. There is no independent pytest rerun.** Ordinary
RUN receipts lack a tested-tree digest, so their source binding is more limited
than the fixed grading-tree checks.

Unknown dispatches, missing observations, and infrastructure voids remain
distinct. A replayable void does not establish the result of an unreceived
execution. Requested test selectors and skipped cases do not establish executed
pass/failure exposure. Retained output captures support record consistency;
they do not independently reproduce execution.

## Render a descriptive figure

```bash
python -B -m studies.steward_feasibility_figure \
  --evaluation /path/to/outputs/evaluation/evaluation.json \
  --output-dir /path/to/outputs/figures
```

Both flags have protocol-specific defaults; supply them explicitly to select
your input and destination. The renderer reads only the evaluation JSON. It does
not replay sessions, consult the raw evidence, modify frozen artifacts, or run
repository tests.

The renderer requires the supported evaluation schema, a passing feasibility
gate, and the implemented Feasibility 2 design: three arms, eight positions per
arm, one identified season per arm, and the fixed planted-test schedule. It
requires complete records, consistent task identities, finite measurements, and
agreement between the work cutoff, forecast, and common public-check receipt.
Missing or void observations are not imputed. These are input requirements, not
reported collection results.

It writes the following files, using the stem `feasibility2-forecasts-work`, and
prints their paths:

- `.png` and `.svg`: forecast/outcome and charged-work panels.
- `.csv`: exact plotted values.
- `-caption.md`: caption and alt text.
- `-metadata.json`: input path and digest, plotting version, and validation scope.

Existing files with these names are replaced. The work split is
`score.precheck_work` and `score.work_spent - score.precheck_work`, through the
final decision and excluding review. It is distinct from work after the first
observed planted-test failure. Figure validation checks the supplied evaluation;
it is not a second evidence replay.

## Interpretation and validation limits

These tools provide descriptive summaries for their prescribed protocol. They do
not establish treatment effects, independent replication, or general efficacy.
Recorded claim-use and attribution declarations do not prove semantic support or
causal understanding. Launch records and memory-channel checks cannot verify an
inaccessible model context or independent operating-system identity.

The synthetic fixtures in `tests/test_steward_feasibility_report.py` exercise
descriptive calculations, missingness, rejection auditing, retained-output
handling, and safe HTML embedding. They contain no empirical session collection.
Passing such fixtures would validate those behaviors, not certify a supplied
archive, an execution environment, or a scientific conclusion.
