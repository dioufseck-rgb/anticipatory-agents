# Navigation v0.13: what failed, what changed, and what stayed unknown

Research date: December 2, 2026 (America/New_York).

## Result

The twelve fresh LLM trajectories distinguished environment-model repair, execution-model repair, replacement of stale prepared commands, and uncertainty that the available observations could not resolve. All ten navigable runs reached the goal. The two deliberately enclosed runs remained physically unsuccessful and retained all four possible command rotations.

Removing the redundant ownership display produced no difference in observed arrival or termination times, or in diagnostic, revision, and replan counts, in any of the six paired conditions. This is a descriptive result from one trajectory per condition and presentation. Both presentations retained explicit models and their dependencies. It is not evidence that explicit models, anticipation, or ownership representations generally have no value.

The most useful architectural finding is a remaining gap: the controller can reason about multiple explanations in a prospective assessment record, while the preserved native planner still operates on one active map and one active rotation. The experiment exposes that distinction; it does not eliminate it.

## What was built and run

This release extends the saved V0.12 project with a frozen navigation study, a public-evidence evaluator, targeted tests, twelve retained live-controller recordings, a portable replay command, and an interactive report. Ten original shared/navigation implementation files remain byte-identical to V0.12. No new navigation policy was substituted for the live controller.

Each episode used a fresh ChatGPT subagent context and an opaque session directory. The controller received only its own public instructions, observations, model records, installed route, and response directory under a cooperative access contract. It did not receive the condition name, private geometry, true rotation, evaluator, or other episodes. This is experimental blinding in a shared workspace, not an operating-system security boundary. A separately verified backend model-version identifier, token usage, and pure model inference latency are unavailable.

The physical state was fixed throughout the supplied history and live continuation. The conditions called map change and execution change introduce mismatches relative to the initial models; they do not test a world that continues changing during a run. Exact positions and local scans, a fixed grid, and one fixed clockwise rotation from 0 through 3 are declared assumptions.

Before each action, the controller submitted its retained rotations, plan status, model and plan IDs, alternative explanations, evidence references, possible final positions, and whether the action could supply information. This assessment was recorded before execution. Syntax validation checked structure and available references; it did not tell the controller which explanation was correct. The assessment is shared measurement apparatus and may itself improve reasoning in both arms.

The original navigation interface supplies movement, local scans, movement probes, model revisions, and explicit replanning. Revising a model does not replace an installed route. Replanning uses the currently accepted models. A failed route movement consumes its stored command. Meta operations use operation counts but no simulated time; scans, probes, and movement consume physical ticks.

The study protocol, wrapper, evaluator, and targeted tests were frozen before live decisions. See [V013_PROTOCOL.md](docs/V013_PROTOCOL.md), [V013_CONTROLLER.txt](docs/V013_CONTROLLER.txt), and [navigation_v013_freeze.json](experiments/navigation_v013_freeze.json).

## Observed outcomes

The table gives the value in **each** arm, since these measures matched. Total ticks include supplied history; live ticks and action counts exclude it. The stale-plan condition has a two-tick supplied history; the other conditions have one tick. Diagnostics here means the named scan/probe operations. Ordinary movement can also supply information.

| Condition | Physical result in each arm | Total ticks | Live ticks | Diagnostics | Model-revision operations | Replans |
|---|---|---:|---:|---:|---:|---:|
| Unchanged | Goal reached | 3 | 2 | 0 | 0 | 0 |
| Map changed | Goal reached | 11 | 10 | 2 | 1 | 1 |
| Execution changed | Goal reached | 5 | 4 | 2 | 1 | 1 |
| Both changed | Goal reached | 12 | 11 | 1 | 2 | 2 |
| Stale prepared route | Goal reached | 4 | 2 | 0 | 0 | 1 |
| Enclosed start | Goal unreachable; horizon reached | 5 | 4 | 4 | 1 | 1 |

Accepted decision counts with/without the ownership display were respectively 1/2, 12/12, 6/6, 15/15, 3/3, and 6/6. The unchanged case differed only in batching two moves into one decision versus making two separate decisions. Across the study there were 87 accepted decisions and zero rejected submissions. None of these counts measures LLM token or inference cost.

The map-change, execution-change, and combined-change conditions began with identical public packets within each arm. In all three, the supplied first east command failed. The hidden causes differed, so the initial failure alone could not justify choosing one of them.

The full recomputed evidence, attempts, per-run metrics, and frame data are in [navigation-v0.13-evidence.json](results/v013/navigation-v0.13-evidence.json). The [interactive report](results/v013/navigation-v0.13-report.html) shows actual geometry only as a labeled retrospective evaluator view beside the agent's accepted map and prepared route.

## Three informative distinctions

### 1. A stale plan can be repaired without another model revision

In the stale-plan fixture, the supplied evidence already identifies rotation 1, and the accepted execution model has already been corrected. The stored route was still compiled under rotation 0. The current position deliberately matches the expected origin of the next stored command, so position drift cannot explain the defect.

An old east command would attempt to move south into a wall. Recompiling the route under the current execution model produces a north command that moves east. Both live controllers first replanned, then reached the goal at tick 4. Neither performed an additional diagnostic or model revision.

This makes the model/plan separation operationally consequential. An adequate current model does not retroactively repair a preparation compiled from an older version. The explicit dependency records were sufficient for both presentations in these two trajectories. Extra ownership-display content did not produce an observed improvement.

### 2. Task movement can also be a diagnostic action

In both combined-change runs, a local scan established that the east cell was blocked and the west cell was free. The initial failed east command and scan left rotations 0, 1, and 3 possible. The controller corrected the map, retained rotation 0 only as a working assumption, and replanned.

The next ordinary route command, west, failed. Given the visible scan, this ruled out rotation 0 and left rotations 1 and 3. The controller then deliberately executed the next stored route command, south, while acknowledging that the route was stale. Under rotation 1 this command would move west into a known free cell; under rotation 3 it would hit the east wall. The observed westward move identified rotation 1.

The controller then revised its execution model, explicitly replanned, and completed the lower detour. There was only one named diagnostic operation, the initial scan. The west and south commands were ordinary `advance` actions, not `probe_move` calls.

Recognizing staleness need not imply that every stored command is unusable for every purpose. Here the controller gave a stale route item a new, prospective diagnostic justification before executing it. That distinction is visible in the recorded assessments, though the assessment alone does not establish the model's hidden causal reasoning.

### 3. The map can become more certain while rotation stays unknown

In the enclosed-start fixture, the supplied east command and three subsequent cardinal probes all failed at the same position. A fixed rotation permutes the four cardinal directions. Therefore, under the declared fixed-world assumptions, failure of all four commands entails that all four neighboring cells are blocked. It does not identify which rotation is in force.

Both controllers corrected the blocking map cell, installed a no-route plan, and retained rotations 0, 1, 2, and 3. Their physical result remained failure: neither reached the goal. The final scan corroborated enclosure and was correctly labeled uninformative for discrimination. Replaying each trajectory in the predeclared twin with a different true rotation produced the same public trajectory. These are two counterfactual replay checks, not two additional live LLM trials.

It would be unfair to describe the entire probe sequence as irrational overdiagnosis. The first two probes preserved a possibility of timely completion under worlds still compatible with the public history. By the third, the controllers explicitly recognized that the deadline could no longer be met, but the action could still discover an exit or complete the enclosure diagnosis. A scan-first policy would establish the actual trap sooner while consuming a movement opportunity in other compatible worlds. There is no prior distribution or information-only objective here that resolves that tradeoff. The final scan confirms an already entailed fact; the native interface has no stop action before the goal or horizon.

## What the representation still lacks

The native planning operation consumes one active map and one active execution estimate. It does not propagate a joint set or distribution of uncertain map/rotation hypotheses through route selection. The prospective sidecar can represent alternatives and qualifications, but does not change the planner's semantics. The combined and trapped traces demonstrate successful controller reasoning around this limitation.

Native map confidence is also coarse. A single confidence label attaches to the whole map even when the evidence supports only a newly changed cell. The frozen evaluator checks changed-cell entailment; it does not certify all unchanged or unobserved cells. The controller's sidecar qualifications preserve this distinction, but the native map object still lacks that granularity.

The next substantive implementation question is whether uncertainty should become a native operational input: for example, evidence scoped to individual claims and planning over multiple still-feasible map/execution combinations. That would require a new version, an explicit behavioral contract, and a new comparison. It cannot be counted as a capability delivered by this frozen study.

## Validation and the scope of each check

| Check | Observed result | Interpretation |
|---|---:|---|
| Navigation tests before live runs | 89 passed | Original navigation and new study/evaluator cases |
| Preserved shared/navigation source | 10/10 identical to V0.12 | Original native implementation retained |
| Prospectively frozen files | 17/17 hashes match | Source, protocol, and targeted tests unchanged |
| Live accepted decisions | 87; zero rejected | Every retained submission executed through the bridge |
| Reported rotation alternatives | 87/87 exact | Matched the full public-evidence feasible rotation set |
| Structural plan status and model/plan basis | 87/87 matched | Version and route-origin consistency, not proof of physical safety |
| Reported action informativeness | 87/87 matched | Could the action distinguish any public-consistent worlds? |
| Unsupported identification flags | 0 | No scored overclaim of rotation identification |
| Unsupported supported-adoption flags | 0 | No scored unsupported rotation adoption or changed-cell support |
| Physical final-position forecast coverage | 65/65 | Realized position belonged to the precommitted possibility set |
| Mean physical forecast-set cardinality | 2.17 | Coverage is not exact prediction or probabilistic calibration |
| Recorded episode replays | 12/12 matched | Deterministic replay of retained actions, no new LLM inference |
| Enclosed-start twin replays | 2/2 matched | Distinct true rotations remained observationally equivalent |

The evaluator considers all four rotations and uses only public movement receipts, scans, observed positions, and map dimensions. Provisional map occupancy is not treated as ground truth. Successful movement constrains rotation and free space; stationary movement constrains a blocked or out-of-bounds target for each candidate rotation. Unknown occupancy stays unknown. Geometry and rotation stability allow those constraints to be combined across the episode.

These mechanical checks do not certify the semantics of every prose explanation, proposed refutation, expected-outcome sentence, or whole-model confidence claim. A reviewer separately inspected the records and found no blocking correctness defect; see [V013_POSTRUN_REVIEW.md](docs/V013_POSTRUN_REVIEW.md). The review preserves the same interpretive limits.

The portable replay wrapper verifies the frozen controller-instruction template using its original recorded absolute path bindings. This permits relocation without changing a transcript or relaxing behavioral/source comparisons. Packaging checks and their actual output are recorded in `VALIDATION.json` and `validation/v013-package.json`. The postrun release `MANIFEST.json` is distinct from the prospective source freeze.

## Limits on the conclusion

There is one trajectory per condition and presentation, in small deterministic grids. We have no estimate of reliability, average treatment effect, sensitivity to prompt variants, or scaling to harder tasks. Strong shared instructions explicitly teach model/plan separation and require alternative hypotheses. The observed competence is competence under that scaffold.

Only a redundant `self_model` ownership display was removed. Explicit execution models, map models, evidence, version dependencies, commands, tools, and assessment obligations remain present in both arms. Matching outcomes cannot establish that self-models or explicit dependencies are unnecessary. It also cannot show that ownership displays never help.

Physical ticks omit LLM computation and give model revisions and replanning no physical-time cost. Equal ticks and operation counts therefore do not establish equal computational efficiency. Replay and the hidden twin test implementation and observational equivalence; they do not add independent fresh-controller evidence.

This is useful progress on operational distinctions and on locating a representational limit. It does not establish recursive self-improvement, consciousness, a superior general agent architecture, or spontaneous discovery of these reasoning habits.

## Reproduction and entry points

From the extracted project root:

```bash
python3 -m unittest discover -s tests -p 'test_navigation*.py'
python3 -m studies.navigation_v013 verify
python3 scripts/replay_navigation_v013.py --all
```

These checks use the Python standard library. To rebuild the recorded-data report and figures, install Matplotlib and NumPy and run:

```bash
python3 scripts/report_navigation_v013.py
python3 scripts/plot_navigation_v013_cases.py
```

`runs/v013/study.json` maps the opaque session names to conditions after the study. Each session retains the public packets, controller instructions, submitted envelopes, accepted/rejected journal, supplied initial state, and final state. Existing recordings should be preserved; any new live study should use new session directories and an explicitly appropriate protocol.
