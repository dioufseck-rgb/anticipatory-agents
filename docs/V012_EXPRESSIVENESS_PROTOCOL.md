# V0.12: commitments as an expressiveness experiment

## Question

Can the existing model–plan–act framework represent an assistant whose present
work depends on expected future events, its own future work, and obligations
created by earlier actions?

This is a representational walkthrough. It does not estimate task quality,
prediction accuracy, productivity, or superiority over another agent. One live
language-model controller is used for each of three simulated scenarios. No
real proposal, calendar booking, or communication is sent.

## Common task and supplied expectations

A proposal is due Friday. Inputs are initially expected Thursday. A reviewer is
available Wednesday. The agent can prepare structure and assumptions before
receiving numbers. It must reason about its own work durations and the scope of
review that can remain valid after the document changes.

Initial event expectations are supplied. The controller is not asked to infer
an undisclosed timetable. Later events are observed only when they occur.

| Walkthrough | Event change | What it can reveal |
| --- | --- | --- |
| `normal` | Inputs follow their initially supplied arrival expectation | Present preparation of a reviewable partial artifact despite a later input dependency |
| `early_inputs` | Inputs arrive earlier than initially expected | Correction of the world model, preparation sequence, or review scope |
| `review_cancelled` | The reviewer cancels after the initial availability notice | Explicit treatment of a changed arrangement and remaining delivery obligations |

The exact simulator contract defines timing, action duration, and submission
requirements. This protocol does not preassign a preferred sequence of actions.
A failed submission or unmet obligation remains part of the result.

## Distinctions to preserve

1. An expected external event is different from an observed event.
2. An estimate of the agent's own capacity is different from external availability.
3. A tentative plan is different from an accepted commitment.
4. Observing evidence, adopting a model, installing a plan, and executing an
   operation are distinct transitions.
5. Reviewing a particular component version does not review all later versions
   or components added afterward.
6. A contingency is a prospective conditional continuation, not an action that
   has already happened.

The agent's finite self-description includes ownership of its environment model,
self-model, plan, and other records. It does not establish consciousness or
provide a predictive model of the language model's internal reasoning.

## Rubric fixed before the live walkthroughs

Each check is reported separately, with exact trace evidence. There is no total
score or leaderboard.

- **Represented:** the required distinction has an explicit populated record,
  but the available trace does not demonstrate the relevant transition or use.
- **Demonstrated:** the trace contains the stated observable relationship or
  transition. This means demonstration in this recorded walkthrough only.
- **Not demonstrated:** the required evidence is absent, malformed, or
  contradicted. A missing or unfinished recording must never be called a pass.

| Check | Observable basis for demonstration |
| --- | --- |
| Future expectation and present choice | An installed plan records a future condition, its effect on the present choice, and an expected consequence; that exact plan has an execution receipt. The report establishes an explicit recorded relationship, not hidden causal reasoning. |
| Environment and future self | A plan references both owned model versions, records a future-work projection, and is executed. The models, projection, and rationale are shown for inspection; mere field presence does not certify that the projection is sound. |
| Plans and binding commitments | Model adoption or replanning occurs while commitments exist, and the ledger remains unchanged across that transition. Explicit ledger events are displayed separately. |
| Observation, adoption, planning, execution | At least one accepted model-revision transition preserves the installed plan, followed by a separately installed and executed plan. |
| Conditional alternatives | A plan records a contingency before its trigger; a later plan explicitly links to that contingency and an already observed evidence record. If no branch is needed, the condition can be represented without being demonstrated. |
| Review scope and artifact versions | A review covers particular component versions and a later artifact change leaves some coverage applicable and some missing or stale, as shown by receipts and versions. No blanket review claim is inferred. |
| Correction and provenance | An accepted model revision follows new observations and cites at least one of them; a subsequent executed plan depends on the newly adopted model. This is evidence linkage, not certification of the revision's truth. |
| Common interface and replay | A completed common-bridge session has a successful deterministic replay under the current implementation. Replay performs no fresh language-model inference. Missing replay evidence is reported explicitly. |

Automated classifications are intentionally narrow structural checks. The HTML
report includes raw plans, decisions, observations, commitments, artifact and
review records so the interpretation can be inspected. A record marked
"demonstrated" is not a judgment of the quality of the action or prose.

## Reading the result

Keep three questions separate:

- What distinctions can the adapter represent?
- Which distinctions did each live controller actually use in its trace?
- What remains untested or unsuccessful?

These scenarios primarily change the environment. They can demonstrate an
explicit model of future self-capacity without demonstrating successful
learning or correction of that capacity. Three walkthroughs do not establish
general reliability, and identical scenario prefixes do not make independently
sampled controllers a controlled causal comparison.

## Report command

From the repository root:

```bash
python scripts/report_commitments.py --runs runs/v012 --output results/commitments
```

The generator reads the scenario-to-session mapping in `runs/v012/study.json`;
`--mapping PATH` can select another study file. Live session paths are opaque
(`session-a`, `session-b`, `session-c`), and the controller receives no scenario
label or mapping. The generator writes `expressiveness.json` and a
self-contained `index.html`.
It reads actual public snapshots and raw common-bridge transcript artifacts;
default replay verification also reads the recorded private checkpoints through
the existing common bridge. Private scenario state is never embedded in the
HTML or report JSON. Use `--skip-replay` for a report based only on public
artifacts; replay then remains unverified.
