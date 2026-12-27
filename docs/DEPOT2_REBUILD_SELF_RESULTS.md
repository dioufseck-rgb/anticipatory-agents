# Reconstructed Depot-2: frozen self-model result

26 December 2026. Offline; zero paid or LLM calls. New implementation and new evidence, not an exact reproduction of the unavailable historical Depot-2.

The complete development matrix selected 128 paired futures, an eight-week horizon, and tuned-rule continuation. The behavioral test uses that frozen count and horizon, with the prespecified eight fresh seeds 780000–780007, 104 weeks, and four paired arms. Its finite cycle makes one planner choice followed by seven deployed rule choices. It is a separate diagnostic, not the primary weekly-replanning policy. The model of world dynamics and the executable behavioral rules are supplied.

All 32 episodes completed. There is no established operating-cost benefit from the correct self-model in this sample, despite its exact conditional prediction of subsequent rule actions.

| Behavioral forecast | Safeguard | Mean accrued cost | Completed | Conditional prediction errors | Forecast weeks |
| --- | --- | ---: | ---: | ---: | ---: |
| Old heuristic (wrong) | Absent | $396,838.57 | 8/8 | 267/728 | 958,464 |
| Deployed rule (correct) | Absent | $397,331.64 | 8/8 | 0/728 | 958,464 |
| Old heuristic (wrong) | Present | $397,480.68 | 8/8 | 268/728 | 872,448 |
| Deployed rule (correct) | Present | $397,831.16 | 8/8 | 0/728 | 872,448 |

Correct-self cost savings, with 2,000-resample paired-seed 95% intervals, are −$493.06 [−$1,482.53, $441.22] without the safeguard and −$350.48 [−$1,033.16, $207.28] with it. Both intervals include zero. These are eight-seed synthetic-design estimates, not population guarantees. Neither a cost advantage nor a harmful effect is established.

The correct and wrong self-model arms use equal forecast-week budgets within each safeguard condition. Removing the safeguard admits more candidate actions and increases computation. Mean whole-episode CPU times range from 0.697 to 0.772 seconds; a separate warmup used 1.373 CPU seconds and 36 forecast weeks plus one native week. Business cost excludes computation time.

The independent replay audit passed for every saved native transition: 3,328 actual weeks and 2,912 conditional behavior checks. It verified trajectory continuity, final states, costs, legal selected action/value consistency, forecast counters, and source snapshots. Twelve focused self-model/novelty tests also passed. Source hashes were checked against the development freeze before execution and stayed unchanged during execution. There were no failed or stopped episodes.

Evidence: `results/depot2-rebuild/self-model-001/summary.json`, `audit.json`, `manifest.json`, full compressed trajectories, final states, source snapshots, and per-episode summaries. This result does not establish an LLM's ability to learn a self-model or construct, recognize, or repair a world model.

Reproduce into a new output directory from the repository root:

```bash
python -m studies.depot2_rebuild.self_model --frozen results/depot2-rebuild/development-001/FROZEN_SETTING.json --preparation results/depot2-rebuild/prepare-002/preparation.json --out results/depot2-rebuild/self-model-reproduction
python -m studies.depot2_rebuild.self_model_audit results/depot2-rebuild/self-model-reproduction
python -m unittest discover -s tests -p 'test_depot2_rebuild_self_novelty.py' -v
```

To audit the archived run after later source changes, execute its exact saved package:

```bash
python scripts/replay_depot2_self_snapshot.py results/depot2-rebuild/self-model-001
```

After the experiment and its initial replay audit, publication support changed `archive.py` (trace transport) and `report_planner.py` (report rendering). The frozen numerical and self-model sources were unchanged. The original `audit.json` and all 14 saved source files remain preserved. The snapshot replay command imports the saved package in isolation, replays the same 3,328 transitions with its exact audit function, verifies every recorded source hash, and writes a separate `snapshot_replay_audit.json`. Its temporary evidence view keeps the original audit receipt untouched.
