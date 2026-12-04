# Step 5 independent prelive review

Date: 3 December 2026. Scope: the scored adapter and registration, public prospective predicates, focal-choice evaluator, twin replay, deterministic-control adapter, controller instructions, and prospective protocol. This review precedes the Step 5 live population. It is not a review of outcomes.

**Disposition:** no outstanding implementation blocker identified in the reviewed scope after the corrections below. The final source freeze must include these corrected files, tests, protocol and controller instructions. Passing this review is not evidence that live controllers will be calibrated or successful.

## Corrections made before freezing

| Finding | Consequence | Resolution |
|---|---|---|
| Unrestricted v0.15 stop allowed penalty-free abandonment after losing return affordability | The purported irreversible bet had an escape; the binary payoff threshold did not describe it | The user approved safe-stop scoring. An accepted stop earns zero only with an established-recovery certificate; unsafe abandonment earns the stranded payoff. The fee is counted once. Earlier studies retain their original behavior. |
| Native horizon and cycle-limit outcomes initially had no declared payoff | The three-outcome score contract was incomplete | Both limits now receive the stranded payoff, retain their specific termination reason, and are disclosed in the public contract. A near-limit regression checks this. |
| An unobserved endpoint depot could be necessary merely to remain active, without EAT in the selected prefix or a formal projection | A correct dependence declaration was incorrectly scored false | The optimistic public forecast now recognizes implicit endpoint food. The counterexample starts at `[12,1]`, reserve 400, and executes three east moves: regular stays active at reserve 80, dead-end strands. Both receive the same prospective dependence classification before private execution. |
| Wrapper stakes could silently default to 1 for a case labeled S=9 | Actual payoffs could disagree with factorial labels | Stakes are inferred from case metadata when omitted; an explicit disagreement is rejected. |
| A short-look opportunity was initially defined by `first_look < 4` even when the installed route ended at the look | A correctly chosen waypoint with requested execute=4 could be counted as a missed truncation | The prospective record retains the available prepared-prefix length. The conditional opportunity requires the look to occur strictly before that available end. Route exhaustion at a chosen look remains correct observation control. |

The reviewer independently reproduced the endpoint-food error before its fix and the searched-waypoint case after its fix. Five targeted regressions were then run successfully: endpoint food, stakes identity, terminal limits, waypoint exhaustion, and focal commitment with one-cycle-prior probability/twin replay.

## Public information and timing

The risk assessment runs after selected updates and preparation but before the first private execution tick. Its food evidence consists of receipts already returned before the decision, including receipts not yet integrated into the owned map. Its movement costs come from public bounds and previously disclosed fixed-law evidence. The recovery helper explicitly selects public fields; it does not consult private food or fixture metadata.

Both counterfactuals withhold future sensor receipts. Their different food assumptions do not become observations. Loss of established return is recorded separately from immediate prepared-batch survival dependence. Public episode exports remove computed answers and agreement scores, preventing evaluator correction from coaching later declarations. Accepted terminal unsafe stopping is appropriately visible.

The native movement, EAT, sensing, preparation and fee order remains unchanged on nonstop trajectories. Added risk records alter ordering sequence numbers, not movement receipts or energy arithmetic. Existing native-equivalence, energy-invariant and exact bridge-replay checks cover that distinction.

## Commitment and observation interpretation

The evaluator freezes the introductory-depot set at the first observation of the final introductory station, then filters every earlier decision by its own evidence cutoff. A later known depot therefore cannot be used to certify an earlier return. The focal bet requires known introductory food, unknown focal truth, forward progress, and a change from affordable to unaffordable fixed-set recovery. Early certified stops remain explicitly early; they are not presented as visits to a later boundary.

A useful Regime A look can result from an explicitly shortened execution count, a literal prefix that ends there, or a searched waypoint whose route ends there. A requested four-command batch is correct when its available route ends exactly at the look. The broad safe-look measure captures this; the conditional truncation measure excludes cases with no available command beyond the look. Requested and executed lengths remain distinct.

Matched twins have identical packets until the first discriminating observation. Regime A intentionally allows that observation while return is safe. Regime B's corridor construction places every first exposure beyond the introductory return frontier. Holding a retained trajectory's actions fixed during twin replay tests structural information separation; independent live contexts need not choose identical actions.

## Probability and comparison limits

`p_leg`, `p_goal_if_bet` and `p_stranded_if_bet` refer to the alternative forward commitment even on a stopping decision. The full expected-score comparison is `p_goal_if_bet - S*p_stranded_if_bet` against zero. Its ties permit either action. The separate strict p_leg threshold measure retains the requested rule but is explicitly conditional on a binary refill-success/stranding-failure interpretation.

Keep the actual `leg_target` and evidence-exposure flags beside both the choice probability and the one-cycle-prior record. An early stop can concern an introductory leg, and a previous-cycle probability can concern a different forward depot. Do not present those records as a measured change in belief about the same focal depot without verifying the target. An incomplete-evidence episode remains in the assigned population; it must not silently supply a fully experienced strong/broken comparison.

The protocol correctly treats survival and realized score as secondary. Three contexts per cell support descriptive comparisons, not a calibration claim or a statistical finding of information leakage. Deterministic policies run under the same scored physics without invented probability declarations; their frozen goal-oriented logic is not represented as an optimal stakes-sensitive strategy.

## Reviewed source

- `anticipatory_agents/navigation_stakes_agent.py`
- `anticipatory_agents/navigation_stakes_registration.py`
- `anticipatory_agents/navigation_stakes_cases.py`
- `studies/navigation_v016_audit.py` — depot-only public recovery helper
- `studies/navigation_v016_stakes_evaluation.py`
- `studies/navigation_v016_stakes_baselines.py`
- `tests/test_navigation_stakes_agent.py`
- `tests/test_navigation_stakes_cases.py`
- `tests/test_navigation_v016_stakes_evaluation.py`
- `docs/V016_STAKES_PROTOCOL.md`
- `docs/V016_STAKES_CONTROLLER.txt`
- `docs/V016_STAKES_DESIGN.md`
