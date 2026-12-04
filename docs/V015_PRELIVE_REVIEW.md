# Prelive review: v0.15

No live controller had been launched when this review was written. Three independently assigned implementation owners reviewed planner, case/baseline and evaluator concerns; the planner owner separately reviewed the root-owned adapter, protocol, controller instructions and study wrapper without editing them.

## Issues resolved before freeze

- Combined evidence adoption, pattern construction, planning and execution into one charged cycle rather than separate arbitrary API fees.
- Made eating an explicit prepared command; tested zero-reserve recovery inside a paid cycle, inability to buy a new cycle at zero, and terminal-goal arrival without a future fee.
- Added monotone record sequencing so a legitimate forecast followed by a same-cycle observation remains prospective.
- Added literal prepared command batches, equally available to live and deterministic controllers, so reactive rules can choose their own meals without borrowing automatic resource planning.
- Preserved full-reserve EAT because it can legitimately align a decision-fee boundary before a long leg. Search minimizes commands and records all such meals.
- Corrected the original long-gap exception's impossible onward leg by adding the same lower-route depot to both regular and exception members.
- Kept cost bounds, provisional point forecasts, adopted deterministic laws and exact current reserve distinct. Dispatch point forecasts explicitly identify their estimate basis even when a searched plan uses upper bounds.
- Restricted fresh food forecasts to cells absent from every prior raw receipt, including unintegrated evidence. Withdrawal preserves historical scoring.
- Distinguished literal preparation from searched-plan influence. Corrected positive-food dependency/refutation flags so a predicted absence is not reported as a promised meal.
- Included next-decision fees, batch fees, final EAT, historical adopted bounds and remaining command/cycle limits in public recovery certificates.
- Corrected an opportunistic one-command policy's repeated-meal loop with a once-per-visit rule derived from actual receipts.
- Clarified that the unchanged generic organization view retains historical structural operation names while cycle is the only native action here.
- Made an initially unaffordable state terminal rather than leaving an active state that could never submit a legal decision.

## Verification completed before live population creation

The navigation test gate covers preserved navigation behavior plus the new mechanics, planner, cases, baselines and evaluator. Planner optimality was checked against an independent exhaustive resource-state search on 45 seeded small fixtures. Native bridge replay includes a retained rejected stale-packet submission. Evaluator tests include public-result invariance under hidden-truth changes and a synthetic trace where recovery is supported at disclosure but lost by batch return.

All 4,628 retained v0.14 files outside the four replaced release-root metadata files matched the prior release byte for byte. Those root metadata originals are also retained under docs/V014_*.

A validation sweep of 144 ladder rollouts and 36 plain on-path controls completed with zero rejected submissions and zero energy-ledger residuals. These are deterministic validation data, not live controller observations. The official baseline result is regenerated from frozen source. Native oracle witnesses reached the goal in all four live fixtures: 27 commands for each gap-6 case and 34 for each gap-8 case. One-command opportunistic eating and the oracle matched the analytic free-decision on-path feasibility boundary for spacings 1 through 12. Search failures at gap 10 are described only as absence of a witness under the declared reference policy.

## Boundaries retained intentionally

Known geometry isolates resource forecasting and reduces territory complexity relative to v0.14. Permanent depots and deterministic terrain classes simplify stock and expenditure learning. Confidence claims and timing choices are recorded, but four live traces cannot establish calibration or comparative LLM reliability. The fixed cycle fee tests affordability; host latency does not advance simulated metabolism. Shadow routes establish explicit model influence, not causal episode benefit. A cooperative public-file boundary is enforced by controller instructions, not an operating-system security sandbox.

Read-only review found no remaining blocking native, source-freeze, packet-privacy, or comparison-contract defects.
