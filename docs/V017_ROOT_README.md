# Anticipatory agents v0.17: closing the corridor studies

Date: 3 December 2026.

This release completes three requested follow-ups to v0.16:

1. A recording-only explanation of the live controllers' gap-9 exception
   advantage. No new policy runs, model calls or interventions enter that
   analysis.
2. Twelve new Regime B episodes at S = 3. Each controller records an immutable
   focal probability before S is disclosed, then chooses under the revealed
   payoff. Safe return is required for the zero-score stopping outcome.
3. Six Step 6 instruction-ablation episodes, deleting the exact introductory
   invitation paragraph while retaining the action contract and its examples.

Start with `FINDINGS-v0.17.md` or open
`results/v017/navigation-v0.17-report.html`. The report is self-contained and
includes all new episode rows, submitted decisions, the complete protocols,
figures, and an interactive view of the explicit maps. Its twenty-one replay
episodes comprise eighteen new episodes and three retained gap-9 exception
episodes. The free forecast exchange is a separate replay boundary, with
unchanged position, reserve and evidence.

## Evidence and source layout

| Path | Contents |
|---|---|
| `docs/V017_GAP9_EXPLANATION.md` | Full post hoc receipt, fee, route and model explanation |
| `results/v017/navigation-v0.17-gap9-explanation.json` | All five compared traces and 51 accepted decisions, with original source pointers |
| `docs/V017_DELAYED_STAKES_PROTOCOL.md` | Prospectively frozen twelve-episode protocol |
| `docs/V017_DELAYED_STAKES_DESIGN.md` | Quote transaction, masking and acquisition-guard semantics |
| `docs/V017_DELAYED_STAKES_RESULTS.md` | Full delayed-stakes findings and limitations |
| `docs/V017_ABLATION_PROTOCOL.md` | Exact ablation and prospective measures |
| `experiments/navigation_v017_ablation_instruction_diff.json` | Removed paragraph and exact controller hashes |
| `docs/V017_ABLATION_RESULTS.md` | All six ablations and historical comparison |
| `results/v017/navigation-v0.17-ablation.json` | Full ablation recordings, histories, measures and replays |
| `results/v017/navigation-v0.17-delayed-stakes.json` | Full delayed recordings, locked forecasts, choices and verification |
| `runs/v017/ablation/study.json` | Six assignments in the registered launch order |
| `runs/v017/delayed_stakes/study.json` | Twelve assignments in the registered launch order |
| `runs/v017/session-*` | Opaque session directories, including all attempts and private evaluator state |
| `validation/v017-disclosure-prefixes.json` | Actual prequote public-surface equality under hidden S = 1, 3 and 9 |
| `docs/V017_POSTRUN_REVIEW.md` | Independent final evidence and interpretation review |

The actors were fresh conversational contexts under a cooperative public-only
access contract. Their allowed reads were their own public files and response
files. This is not an OS security boundary. They received no earlier conversation,
source, private truth, population labels or other actors' histories. The host's
LLM sampling settings were not independently controlled by this study.

## Reproduce analyses without new model calls

From this extracted project directory, Python 3.12 and the standard library
suffice for the engines, core analyses, tests and exact replay. Matplotlib and
NumPy are required only to rebuild the exported scientific figures; Node is
used only for the minimal-DOM presentation check.

```bash
python3 -m studies.navigation_v017_gap9_explanation
python3 scripts/report_navigation_v017.py --study ablation
python3 scripts/report_navigation_v017.py --study delayed_stakes
python3 scripts/audit_navigation_v017_disclosure.py
python3 scripts/plot_navigation_v017.py
python3 scripts/build_navigation_v017_inline.py --output /workspace/corridor-final-studies.html
node validation/check_navigation_v017_inline.cjs /workspace/corridor-final-studies.html
python3 scripts/build_navigation_v017_report.py
```

Report regeneration updates generated timestamps and evidence hashes, so it
changes the final release manifest. To verify the delivered bytes, run the
release validator before regenerating outputs:

```bash
python3 scripts/validate_navigation_v017_release.py
```

The validator checks all six source freezes, navigation tests, all 58 retained
v0.15–v0.17 live episode replays, the complete eighteen-episode new population,
ledgers, disclosure/twin audits and presentation validation. Exact replay
re-executes stored decisions; it does not resample an LLM or count as a new
controller episode. The thirty earlier stakes episodes, six earlier gap-9
episodes and four original v0.15 episodes remain included.

To replay one new retained session:

```bash
python3 -m studies.navigation_v017 replay --session runs/v017/session-OPAQUE_ID
```

Do not reinitialize a completed study or resume its actors. The runner rejects
attempts to recreate an existing freeze or population. New scientific conditions
require a new study identity, new freeze and fresh contexts.

## New implementation

`anticipatory_agents/navigation_delayed_stakes_agent.py` adds a one-time
`forecast` action and pre-disclosure information control around the unchanged
native v0.16 scored cycle handler. Its immutable quote precedes revelation of
S. The exchange costs no energy, command, sensing or paid-cycle slot;
`interaction_count` includes it, while `paid_cycles` does not.

The acquisition guard checks every hypothetical prepared prefix boundary, a
conservative intervention that can change staging relative to v0.16. Early
quotes are retained and flagged. Choices can disagree with the locked report,
and later probability revisions remain separate. The prospective evaluator
reports both the strict p_leg threshold and the full conditional expected score,
with exact decimal ties handled explicitly.

`studies/navigation_v017_ablation_evaluation.py` measures explicit construction
and predicted-depot observation timing. `studies/navigation_v017.py` gives both
cohorts distinct identities and verifies source/instruction hashes on every
submission. Older engines and source freezes are unchanged.

## Source freezes and preservation

- Ablation: `0adce6f209174effdea168f548fd434f06deea03559e787532befb8880421b86`
- Delayed stakes: `bceef640b65b5a6a52b0df21f0b3e0a895b18f9ddc04a16ace395071ba9d7249`

All 6,746 original v0.16 files are preserved byte for byte. The four previous
root entrypoints are preserved under `docs/V016_ROOT_*` so the current root can
describe v0.17. Earlier v0.15 preservation is transitively retained. The source
archive includes all prior evidence, not just selected successes.

`scripts/package_navigation_v017.py` compares every original byte stream against
the retained v0.16 release ZIP, creates a candidate archive, extracts it to a new
location, runs the full validator there, and permits only validation/manifest/
portability metadata to change before producing the final ZIP. The external
`anticipatory-agents-v0.17-release.json` records its SHA256; the archive does not
claim a self-referential hash of itself.

The corridor program closes here. These experiments test model use, scheduling,
revision and consistency of reported beliefs with stakes. They do not establish
calibrated numerical beliefs from a representative data-generating process.
