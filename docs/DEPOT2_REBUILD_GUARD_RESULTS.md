# Reconstructed Depot-2: matched-safeguard diagnostic

26 December 2026. Post-hoc analysis of the reconstructed experiment; no paid calls or live stage. These are new results, not exact reproduction of the unavailable original implementation.

## Finding

The supplied catch-up safeguard prevents the runaway failures seen in the unguarded rule family. All 80 guarded rule episodes complete. Thus the very large planner advantage over unguarded rules cannot be attributed to planning alone. A smaller advantage remains after matching the safeguard, with qualifications about model information and the small reused-seed sample.

The frozen correct-current-model planner has lower mean cost than every primary fixed/rule/refitted comparator in all five conditions. The specified loss-triggered same-state diagnostic therefore has zero eligible states; its supplementary receipt records zero forecast computation. No setting was retuned.

## Guard-only intervention

The rule and refitted rule keep their original coefficients and proposed hours. If preventive maintenance is already open at the weekly boundary, quota is forced to four, exactly matching the planner's supplied restriction. Only this guard is added. Eight original evaluation seeds are reused in each of five conditions, producing 80 additional operating trials / 8,320 native weeks; there are zero new independent exogenous seeds. The primary unguarded results are retained.

Mean accrued 104-week cost; every entry below completed:

| Condition | Fixed | Guarded rule | Guarded refitted rule | Fitted planner | Repaired planner | Correct-current planner |
|---|---:|---:|---:|---:|---:|---:|
|No change|$407,472|$397,847|$396,989|$391,588|$392,847|$391,405|
|Workload increase|$481,872|$491,214|$477,923|$480,684|$468,030|$460,854|
|Capacity loss|$573,567|$591,888|$571,708|$578,478|$550,797|$546,658|
|Failure-law change|$407,472|$401,138|$400,034|$396,253|$397,184|$395,625|
|New job type|$538,544|$549,596|$542,000|$536,645|$538,923|$515,764|

## Residual differences

Positive values below mean planner savings relative to the guarded refitted rule. Intervals resample the eight paired operating seeds 2,000 times. These are descriptive, post-hoc, unadjusted comparisons; the five conditions share seeds and are not 40 independent histories.

| Condition | Correct-current planner saving [95% interval] | Repaired planner saving [95% interval] |
|---|---:|---:|
|No change|$5,584 [$996, $10,223]|$4,142 [$166, $8,704]|
|Workload increase|$17,068 [$12,469, $20,733]|$9,893 [$4,729, $15,520]|
|Capacity loss|$25,051 [$8,569, $39,095]|$20,912 [$11,821, $29,995]|
|Failure-law change|$4,408 [$1,508, $7,611]|$2,850 [$-1,987, $7,847]|
|New job type|$26,236 [$13,616, $42,629]|$3,077 [$-9,449, $13,627]|

The correct-current planner has privileged access to the current world law, while the guarded rules estimate it from public records. Its advantage therefore combines model information and action selection. The repaired planner uses public evidence, but its repair schedule still differs from the refitted rule. Its paired interval favors the planner for no change, workload increase and capacity loss; intervals include zero for the failure-law and new-job-type conditions. This is evidence for the declared bounded controller in this reconstruction, not a general superiority theorem for planning.

For a closer shared-initial-model comparison, the fitted planner and guarded once-tuned rule use the same initial fit. The fitted planner has lower sample mean cost in all five conditions; its paired intervals exclude zero in four conditions and include zero under the failure-law change. Allowing the guarded rule to refit materially narrows this comparison: guarded refitting has lower sample means than a frozen fitted planner under workload and capacity changes, with intervals including zero.

## Failure mechanism in an examined stream

In capacity seed 56000, all four failing unguarded rule variants set quota zero for 48 consecutive weeks, from week 49 through week 96. They complete zero preventive jobs after week 48 and generate 2,124 corrective arrivals. The seed reaches the 2,000-job cap after 97 weeks. These accrued costs are lower bounds, not completed 104-week costs. The correct planner sometimes defers maintenance but its guard forces later catch-up: 110 preventive completions and three corrective arrivals from week 49 onward.

The model-retuned rule observes changing productivity and revises its estimate to about 0.810 at week 61 and 0.751 at week 72, but the rule family continues to defer maintenance while non-preventive backlog exceeds its threshold. Its first retune at week 54 selects threshold eight. Better rate estimates and coefficient retuning do not supply a structural escape from this feedback loop. The separate guard-only intervention tests an explicit escape without adding planning or retuning coefficients. The one-stream trace is a mechanism illustration, not a frequency estimate.

## Receipts and limits

Full guarded trajectories are in the five guard-ablation directories under results/depot2-rebuild. GUARD_COMPARISON.json retains all paired contrasts, source-receipt hashes, failure counts and additional-experience accounting. CAPACITY_FAILURE_TRACE.json retains the selected stream's actions, backlog checkpoints, repair estimates and input-file hashes. diagnosis-supplement-001/summary.json records the unmet planner-loss trigger.

All new work remains offline. The safeguard is supplied by the researcher, not learned by an LLM. Native/reference agreement establishes implementation consistency, not operational validity. Unchanged frozen sources, the original efficacy sample and the post-hoc diagnostics remain separate.
