# Anticipatory agents V0.12 — commitments

V0.12 adds a project assistant as a new configuration of the shared framework.
It represents expected future events, the agent's own future work, accepted
promises, changing plans, and review of versioned document components.

The question is expressiveness: can these distinctions be represented and used
in a recorded anticipatory interaction? These walkthroughs do not estimate
productivity, prose quality, forecast accuracy, or performance superiority.

## Start here

- `results/commitments/index.html`: self-contained report with the three actual
  walkthroughs, evidence references, plans, models, commitments, and artifacts.
- `FINDINGS.md`: interpretation and limitations of the recorded behavior.
- `docs/COMMITMENTS_DESIGN.md`: state, timing, projection, and commitment semantics.
- `docs/V012_EXPRESSIVENESS_PROTOCOL.md`: rubric written before the walkthroughs.
- `VALIDATION.json`: tests, source identity, replay, and report validation.

## The new domain

A proposal is due Friday. Inputs are initially expected Thursday, while a
reviewer has offered Wednesday. The agent can draft structure and assumptions
before numbers arrive, send a scoped review packet, integrate observed numbers,
verify the completed proposal, and submit it.

The three private fixtures share exactly the same initial public packet:

| Case | Changed event |
| --- | --- |
| `normal` | Inputs arrive Thursday as initially expected |
| `early_inputs` | Inputs arrive Tuesday |
| `review_cancelled` | The reviewer cancels Tuesday; inputs still arrive Thursday |

A reservation creates a binding promise to supply a packet. Cancelling a review
releases that packet promise, while delivery remains due. The initial policy
permits an explicit simulated owner waiver of peer review after cancellation;
that acceptance is a ledger event, not a model edit. Own verification,
completeness, deadline, and disclosure still apply.

All reviewers, owners, data providers, messages, and submissions are simulated.
Review receipts are fixture events with specified scope, not judgments of prose
quality. No real communication or calendar booking is performed.

## What transfers unchanged

`kernel.py`, `runtime.py`, `bridge.py`, `serialization.py`, and `__main__.py` are
byte-identical to V0.11. The new domain has a registry entry and profile;
domain-specific semantics live in three new modules:

- `anticipatory_agents/commitments_agent.py`
- `anticipatory_agents/commitments_cases.py`
- `anticipatory_agents/commitments_projection.py`

The common operations remain `revise_models`, `replan`, and `advance`. Model
adoption, plan installation, execution, and observation are separate.

The domain adds an append-only commitment history and a versioned artifact
registry. Plans retain the exact model IDs, artifact versions, and ledger hash
used when they were prepared. Their future steps and contingencies are
prospective records; only the next installed operation executes.

The self-description is finite: the agent owns both its self-model and its
environment model, as well as its plan, memory, commitments, and artifacts.
This represents structural self-reference; it does not establish consciousness
or model the LLM's internal deliberation.

## Run and inspect

The commitments domain, bridge, tests for this domain, and report need only
Python's standard library. Python 3.10 or later is recommended. For the entire
historical numerical suite, install `requirements-runtime.txt` as well.

From the repository directory:

```bash
python -m unittest tests.test_commitments tests.test_commitments_report
python scripts/freeze_commitments.py --verify
python -m anticipatory_agents replay --session runs/v012/session-a
python -m anticipatory_agents replay --session runs/v012/session-b
python -m anticipatory_agents replay --session runs/v012/session-c
python scripts/report_commitments.py --runs runs/v012 --output results/commitments
```

These replay commands reapply recorded decisions. They make no new LLM calls.
The fresh controllers used for the included walkthroughs are documented in
`experiments/commitments_actor_provenance.json`.

To create a new session with a new name:

```bash
python -m anticipatory_agents start --config commitments --scenario normal --session my-project-session
python -m anticipatory_agents inspect --session my-project-session
```

Give an external controller `docs/COMMITMENTS_CONTROLLER_INSTRUCTIONS.txt` and
its session's public packet. The packet contains the exact decision schema.
Write each chosen JSON response to a separate file, then submit it:

```bash
python -m anticipatory_agents step --session my-project-session --decision response.json
```

An external command can also use the unchanged `command` bridge: it reads one
public packet on standard input and returns one JSON decision on standard
output. No LLM provider credentials or automated hosted integration are bundled.
The generic numerical example controller explicitly skips this language-planning
profile rather than supplying a canned project policy.

## Evidence and limits

The three actors use fresh independent contexts and opaque session identifiers.
They receive the same protocol and initial public information; later project
events arrive through ordinary work or waiting. The source, cases, controller
protocol, and reporting rubric were frozen before their first decisions.

The report distinguishes **represented**, **demonstrated**, and **not
demonstrated** for each observable relationship. A populated field alone is not
evidence of learned knowledge, good reasoning, or a causal benefit. All real
initial model estimates are supplied; the scenarios mainly perturb the
world. A hypothetical model-substitution example is separate from live traces:

```bash
python scripts/project_commitments_examples.py
```

It shows that changing the arrival estimate and changing estimated drafting
time have distinct effects on the same proposed sequence. It is not an LLM
performance experiment or an alteration of actual fixture durations.

The full prelive suite passed 609 tests, including 27 domain tests and 6 report
tests. `validation/v012-prelive-tests.json` and its log retain that result.

## Prior work and release integrity

This package retains earlier code, reports, and recordings, plus the exact
V0.11 archive at `history/anticipatory-agents-v0.11.zip`. That archive retains
its own earlier history. The old top-level documents are copied to
`docs/V011_README.md`, `docs/V011_FINDINGS.md`, and corresponding validation and
manifest snapshots.

The old conversation bridge hashes the domain registry. Its frozen V0.11
recordings should therefore be replayed from the retained V0.11 release, whose
source identities are preserved. No old checkpoint or source hash was rewritten
for the new domain registration.

`MANIFEST.json` covers all release content except itself. The release builder
checks the exact prior archive, shared core, current source freeze, completed
recording replay, report validation, archive CRC, and each content hash:

```bash
python scripts/build_commitments_release.py
```
