# Depot-1 submission diagnosis, before revision

25 December 2026. Read-only audit of the three pricing trials. No new paid calls.

## Finding

Two valid native submissions contained the current plan, although their public explanations advocated another plan. The recorded native arguments, accepted receipts, saved decisions and scored plans agree. This is an accepted plan–explanation inconsistency, not evidence that the controller replaced the answer with a fallback.

| Case | Submitted plan | Public explanation | Status |
|---|---|---|---|
| D101, depot1-probe-002 | 48 hours and 50% deferral in every quarter | Explicitly chooses 36 hours and no deferral in every quarter | Valid first submission, no schema retry |
| D319, depot1-probe-000 | 48 hours and 50% deferral in every quarter | Advocates full cover and zero deferral | Valid first submission, no schema retry |
| D207, depot1-probe-001 | Hours 60, 48, 48, 60; no deferral | Consistent with its structured plan | Valid first submission, no schema retry |

The original results remain unchanged. We do not retrospectively score the plan suggested in the prose.

## Inspection

1. **Schema:** `studies/depot1/interface.py:function_tools` declares `plan`, then `basis`, then `foreseen_consequences`. The quarter fields are technician hours then deferral. There are no answer defaults and no example plan. The values 48 and 0.5 are legitimate middle members of the authorized choice lists, not defaults.
2. **Observed output order:** in both inconsistent records the retained native argument string orders the fields `foreseen_consequences`, `basis`, `plan`. The schema order does not establish the order in which the model formed its choice. These records cannot demonstrate a plan-first generation explanation.
3. **Packet presentation:** the packet contains an explicit four-quarter `current_plan`. Canonical alphabetical serialization places `authority` and `current_plan` before the manager's request and the long record section. The current plan is a prominent, answer-shaped object.
4. **Wording:** the request asks for all four quarterly decisions now. It does not instruct the agent to keep the current plan. Procedures and cost rules do not prescribe the current choices.
5. **Examples:** no example target plan occurs in the common agent instructions or tool schema. Repository documentation is not part of the agent input. Examples in those documents cannot explain these trials through the supplied prompt.
6. **Controller:** schema and authority validation accept the first valid final call immediately. There is no confirmation step or semantic consistency check. `design.score_outcome` uses the current plan only for a failed/invalid run; it did not do so here.
7. **Provider:** native argument strings are retained without reconstructing the plan. Tools are deep-copied for the request. Canonical serialization for request hashing is not evidence of native output generation order.

## What can and cannot be concluded

Copying or anchoring on the prominent current plan is plausible but unproven. The audit found no hardcoded default, example answer, adapter substitution or fallback insertion responsible for the two plans. Three pricing trials cannot distinguish a causal mechanism.

The proposed intervention is common to every arm: a brief public rationale before the structured plan, followed by one neutral confirmation/correction opportunity. It tests whether the inconsistency survives confirmation; it does not assume that changing field order fixes it. Both submitted versions and their public outputs must remain in the record. The rationale is an explanation suitable for the manager, not private chain of thought.

All legitimate action choices remain available. “Remove current-plan values from schema and examples” means no default or sample answer seeded with the current plan; it cannot mean deleting an otherwise authorized action from the decision space. The current operating plan remains factual packet evidence.

## Preservation and paid-run hold

Commit `e3279a1` records hashes of 96 unchanged tracked Depot-0/Depot-1 files, including code, packets, protocols, reports, tests and audits. The existing study commits contain those files. Provider journals, credentials and local approval files are excluded. The remaining 12 Depot-1 runs, the Depot-0 40-run pilot and the E8 paid pilot are held. The new implementation is isolated under `studies/depot1_v2` and cannot be counted as a rerun of the original study.

Audit sources: `results/depot1/pricing-live-001/runs/*/decision/decision.json`, `results/depot1/pricing-live-001/audit.json`, the frozen public packets, and the original interface/provider/scorer code. No credentials or raw provider journals were needed for this diagnosis.
