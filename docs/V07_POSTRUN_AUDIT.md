# V0.7 independent post-run audit

Audit date: 2026-12-02. Disposition: **passed; no blocking discrepancy found in the saved experiment, its accounting or the reviewed report claims.** This review changed no frozen source, controller response or experimental result. Machine-readable checks, counts and hashes of the reviewed artifacts are retained in `docs/V07_POSTRUN_AUDIT.json`.

The reviewed record contains exactly eight registered live episodes and forty control episodes. All eight live episodes reached the goal. The single predeclared joint adaptive control also succeeded in every case. Against that control—and, in these records, against the retrospective best ordinary result per case—the LLM has two faster arrivals, five ties and one slower arrival. These are results on the declared constructed cases, not a general superiority or reliability estimate.

## Provenance and preservation

All **27 frozen source/document/test hashes**, the eight assignment files and eight launcher prompts match `experiment_plan_v07.json`. The case definitions also match. The preserved V0.6 archive matches its frozen hash, and all **75 inherited runtime/test files** covered by the preservation check remain byte-identical. The package version file is the declared exception to inherited-source preservation.

The pre-live full-suite record contains **398 passed tests**, with no failures, errors or skips, and declares that no complete benchmark controller outcomes were seen before freeze. The independent pre-live review directly ran the 67 navigation/evaluator tests and inspected that full-suite record. Post-run analysis and report artifacts are distinct from the frozen runtime and comparison rules.

The post-run reviewer reproduced the saved live records, all forty deterministic control records and the aggregate result. All eight recorded-response replays match exactly. This checks the archived decisions and resulting execution; it does not repeat LLM inference or independently verify the underlying model version. The fresh-context designation follows the registered protocol and orchestration, not a property that raw response bytes alone could prove.

## Complete submissions and public boundary

There are **179 submitted attempts: 178 accepted decisions and one rejection**. In session 03, `attempt-008` attached an anticipation to a `replan`, which does not advance simulation time. The runtime rejected it with the recorded schema error. The original response bytes and rejection remain in the transcript. The following corrected submission uses the identical public request, including the same packet identity, position, clock, models and route state. This is a corrected response within the original episode, not a restarted trial.

All **32 final public JSON files** and the request/result projections for all **179 attempts** passed the private-field exclusion check. Ordinary movement evidence discloses the requested command and observed displacement without the actual attempted target or direction. Physical case labels, intervention timing and evaluator correctness flags remain in private/evaluator records. Report views that display physical truth are explicitly labeled as evaluator views.

These checks establish the contents of the interface projections. They do not turn the procedural reading restriction into an operating-system sandbox or certify every possible action outside the recorded interface. No active controller was contacted during this audit, and the reviewer did not change any controller decision.

## Independent accounting and model/route checks

Direct grid accounting in the reviewed release validator computes occupancy and rotated movement independently of `navigation_world`. The reviewer exercised that accounting against the complete records, tied scans to their actual wait receipts, and added separate checks of route compilation, model dependencies, shortest-path lengths, action invariants and prediction outcomes.

| Check | Complete count | Result |
| --- | ---: | --- |
| Live and control trajectories | 48 | Reproduce the saved records and summaries. |
| Physical ticks | 1,448 | Position, command effect, movement flag, time, terminal goal and horizon agree. |
| Local scans | 32 | Cells, position and sampling clock agree with physical geometry and the corresponding scan wait. |
| Hindsight optima | 8 | Earliest arrivals agree with a separate layered reachable-set calculation. |
| Factual owned-model plans | 114 | Referenced map/execution identities exist; route lengths agree with separate BFS. |
| Factual compiled route edges | 1,628 | Commands produce their declared world-coordinate edges under the referenced owned rotation and map. |
| Accepted action-event invariants | 1,372 | Model edits, route installation, clock advancement and route-cursor changes remain explicit and consistent. |
| Prospective prediction records | 160 | Predictions are attached to their pre-action state and original decision. |
| Prediction outcome checks | 303 | Independently recomputed status matches: 266 fulfilled, 37 contradicted. |
| Frozen-route checkpoints | 8 | Selection and prior identities match the installed-route dependency rule. |
| Frozen branches | 40 | Share the declared checkpoint state and obey their command sequence and initial cursor. |
| Frozen-branch ticks | 1,817 | Independent physical accounting agrees through goal or horizon. |
| Branch compiled route edges | 656 | Compiled commands agree with the branch route's own map and execution dependencies. |

Factual plan counts exclude the eight separately implemented hindsight searches. Branch plan/edge counts refer to recorded branch instances, some of which intentionally repeat a factual plan; they are not additional independent experiments. The action-event count covers live episodes and ordinary/current-state controls, while hindsight reference replay has no ordinary action-event log.

The event checks confirm that revising models preserves the existing plan and cursor, replanning preserves physical pose and time while resetting the new route cursor, diagnostics pause that cursor, and failed route attempts still consume items. Event observations concatenate exactly to the physical observation record. Count budgets and final model accuracy agree with the release validator: every final live map is correct and every final live execution model matches the current physical rotation.

Prediction checks can share the same target arrival and depend on the same route. Their counts are therefore not independent samples or a calibrated forecasting-accuracy estimate. Earlier contradicted predictions were preserved.

## Results and counterfactual interpretation

The reviewed arrival table is:

| Case | LLM | Joint adaptive ordinary control | Current-state reference | Hindsight optimum |
| --- | ---: | ---: | ---: | ---: |
| A unchanged | 10 | 10 | 10 | 10 |
| A closure | 28 | 28 | 26 | 22 |
| A rotation | 12 | 12 | 10 | 10 |
| A both | 30 | 32 | 26 | 22 |
| B unchanged | 16 | 16 | 16 | 16 |
| B closure | 37 | 34 | 32 | 28 |
| B rotation | 18 | 18 | 16 | 16 |
| B both | 35 | 38 | 32 | 28 |

The fixed-model control succeeds in two cases, and the map-only control in four. The current-state and hindsight references succeed in all eight, with their information privileges explicitly disclosed. The ordinary-control envelope is a retrospective best-of-three result per case. It happens to equal the single joint adaptive rule here, but does not define a separately deployed policy.

The explanation for the B-closure loss is supported by its transcript: a four-item advance incurred four failed attempts before the scan, compared with one failed attempt for the ordinary adaptive controls. Its three-tick deficit follows those additional attempts. In the combined-change cases the LLM used fewer diagnostics than the joint rule, with arrivals two ticks earlier on A and three earlier on B. These are observed decisions in this pilot, without a measured inference-latency or token-cost tradeoff.

All frozen-route branches were checked, including unsuccessful ones. Corrected-map branches beat restored-prior-map branches in two of four map-changing checkpoints and tie in two. Corrected execution branches beat restored-prior-execution branches at all four execution-changing checkpoints. Current-model routes beat restored-prior-both and retained-route branches at six of eight checkpoints and tie at two. No checkpoint favors the alternative on the declared score.

The two ties are substantive: the first map-only replan in each combined-change episode still uses an incorrect execution model, so every frozen branch fails. A correct map alone is insufficient there. The later execution correction makes the route executable. At that later checkpoint, the prior installed route already depends on the corrected map; “prior both” does not mean restoring both original setup models.

These comparisons hold subsequent commands fixed and suppress further diagnostics or controller revisions. They establish conditional route executability from recorded states, not the outcome of a regenerated adaptive policy. They also do not isolate any causal benefit of the self-reference pointer.

## Report and documentation review

`FINDINGS.md` and `README.md` were checked against the final JSON and controller records. Their arrival times, resource totals, diagnostic explanations, combined-change trace, branch counts and prediction totals match. The freeze claim identifies the cases, runtime, controls, scoring and frozen-route comparison rules; it does not imply that later rendering and release-validation artifacts were frozen in advance.

The standalone HTML embeds exactly the eight live and forty control records, the final aggregate result and the declared cases. The reviewer checked all **194 tick frames** against returned observations, completed events, active model identities, installed-route dependencies, cursor state and physical geometry. Both embedded PNGs match the separate image files byte for byte, and the report has no external resource references. Its recorded input and renderer hashes match the inspected files.

Both final PNGs were visually inspected. All cases and comparison columns are present; successful arrival ticks and failures are labeled separately; path maps, markers, legends and explanatory footnotes are legible without observed clipping. All eight live trajectories are shown, rather than a selected subset.

The separate report-validation record documents execution of the actual embedded JavaScript against a minimal DOM test double, including case selection, tick movement, playback, bounds and visibility pause. This reviewer inspected that record and independently checked the embedded data and frames. **Actual browser rendering, CSS layout and responsive behavior were not tested**, and the documentation states that limit.

## Boundaries of the conclusion

The evidence supports transfer of the owned-model and persistent-route framework to this bounded spatial task. It demonstrates explicit corrections to map and execution representations and observable consequences for compiled-route execution. A strong specified non-LLM rule succeeds as well.

The experiment uses two hand-authored deterministic maps, one LLM context per situation, a supplied initial map, exact localization and a four-member rotation family. It does not estimate general navigation reliability, invent arbitrary model classes, measure consciousness or isolate the contribution of self-reference. LLM inference latency, token use and generation seeds remain unmeasured. The pre-live custom-case occupancy-at-closure caveat remains outside the declared A/B cases and is retained in the README.

No frozen runtime edit, result reset or controller retry was required by this post-run review. Archive packaging and its final manifest are performed after this audit and are not themselves certified by the counts above.
