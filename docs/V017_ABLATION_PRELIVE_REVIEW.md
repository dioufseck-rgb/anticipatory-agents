# Independent prelive review: v0.17 instruction ablation

Date: 3 December 2026. Completed before the ablation source freeze and before
any new ablation live decision.

**Disposition: ready to freeze in the reviewed scope.** No outstanding
implementation or protocol blocker remains for this six-episode ablation.
This disposition does not approve the separate delayed-stakes adapter, which
has its own ongoing review.

## Exact intervention and population

The reviewer independently reconstructed `docs/V017_ABLATION_CONTROLLER.txt`
from `docs/V015_CONTROLLER.txt` by removing paragraph index 1 and replacing
only the study CLI module name. The reconstructed bytes exactly match the new
file. The source and target SHA256 values in
`experiments/navigation_v017_ablation_instruction_diff.json` both match.

The deleted paragraph includes the invitation to construct food models from
experience, along with goal framing, supplied-geometry/hidden-food descriptions,
and recurrence caveats. This broader deletion is explicitly documented in the
prospective protocol. The action contract still describes capture, projection,
withdrawal, conditional planning and a projection-probability example. The
study therefore tests removing the high-level invitation within an informative
contract; it does not remove all pattern-related guidance.

The population contains exactly six unique assignments: gap-8 regular and
exception, three fresh contexts each. The reviewer compared every supplied
case directly with the corresponding initial native case from the retained
v0.15 recordings. All six exactly match, including geometry, food, terrain,
capacity, decision fee, sensor, horizons and cycle limits. No stakes rule or
additional risk declaration enters this population.

The protocol retains every registered episode and attempt, uses opaque session
paths, and prohibits adverse-outcome replacement. It clearly identifies the
comparison with the one old prompted recording per condition as historical.
It does not claim a randomized contemporary comparison or equivalence from
six new episodes.

The final prefreeze runner places both cohorts directly under
`runs/v017/session-<opaque>`, while the assignment manifests remain in separate
study folders. The actor's launch path therefore contains neither the ablation
label nor the delayed-stakes label. This path-only adjustment does not alter
the public view, physical rules or shared runner API.

## Measures and source inspection

`studies/navigation_v017_ablation_evaluation.py` distinguishes any forecast
created by a patch projection from positive food forecasts. The native engine
creates these forecast records only for previously undisclosed target cells.
The evaluator retains construction history even when a projection is later
withdrawn, and separately reports total patterns, projected instances and
influence on searched plans.

Approach measurements reuse
`studies/navigation_v016_gap9_evaluation.py:route_approach`, frozen here before
the first new episode. Target selection uses the predispatch owned model and
prepared route, with prior raw observations excluding already tested cells.
Only untested positive predicted food is an approach target. A target passed
inside a prepared prefix remains in the denominator. Requested length,
executed length, prepared endpoint and actual endpoint remain distinct.

The primary report must keep the distinction between a prepared prefix passing
the first look and actual execution passing it. The inherited field is named
`passed_first_sensor_entry_in_prepared_batch`; a physical interruption may
prevent execution from reaching that point. No projection yields zero explicit
predicted-depot opportunities, not a denominator of failed looks. Short goal
tails do not count as predicted-food looks. Informal forecasts without formal
projections remain a separate descriptive analysis.

## Defect found and corrected before freezing

The initial `rough_cost_adopted` measure tested whether the cost dictionary
contained a `rough` key. That key exists even in the initial prior, so it would
have falsely marked unlearned costs as adopted. The implementation now checks
the current execution model's `learned_terrains` registry. The focused tests
verify false at initialization and true after explicit adoption in a retained
experienced state.

## Checks completed

- Exact source-to-ablation instruction reconstruction and matching hashes.
- Six unique assignments and six exact matches with retained v0.15 cases.
- Source inspection of the new runner, evaluator and inherited route-approach
  selection.
- Independent execution of `tests.test_navigation_v017_ablation` and
  `tests.test_navigation_v017_study`: **six tests passed**.
- All three v0.16 prospective freezes still match their recorded source
  entries: 12 deterministic, 42 gap-9 and 55 stakes entries.

The new runner uses distinct v0.17 study identities, checks the source freeze
and controller-instruction identity at submission, and retains exact native
requests, response bytes and results through the unchanged file bridge. The
shared runner's delayed-stakes metadata keys were coordinated before this
freeze; future changes to this frozen runner would require a new study identity.

The release owner remains responsible for freezing this reviewed specification,
launching fresh contexts, preserving all attempts, and performing final native
replay and energy-ledger checks. The reviewer ran no live episode and changed
no implementation file or earlier frozen source.
