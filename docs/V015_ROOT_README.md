# Anticipatory agents — v0.15

Resource-constrained navigation with observed/predicted/unknown food, an experienced terrain-cost model, prepared meals, and a charged control cycle. Four fresh live recordings, deterministic baseline sweeps, exact replays, and a post hoc batch-length intervention are included. v0.14 and earlier recordings remain intact.

## Results

- All four live controllers reached their goals: 27, 27, 34 and 34 physical commands; 37 paid control cycles in total.
- Five captured food patterns and 13 prospective food forecasts: 10 later correct, 3 false, including a withdrawn false forecast.
- All four controllers explicitly learned rough cost 1.25 from an initial 1.00 point prior. All 96 movement predictions after adoption were exact under the fixed-class contract.
- In the longer exception, the recorded short inspection retained an affordable rescue. A separately labeled replay intervention changing only batch length showed that two additional moves strand the body.
- 144 deterministic ladder runs plus 36 on-path controls. A threshold rule alone is not an adequate baseline.

See **FINDINGS-v0.15.md** and **results/v015/navigation-v0.15-report.html** for the complete interpretation, interactive replay and limitations. The figures and machine-readable evidence are in results/v015.

## Rules

Capacity is 10 energy units; plain moves cost1, rough moves cost1.25 in this population, and each accepted control cycle costs0.2. Internal values are integer hundredths. A cycle can update models, plan, and execute up to4 N/E/S/W/EAT commands. EAT is explicit and restores the reserve at a permanent depot; it counts as a command but costs no energy. Intermediate sensor receipts are visible only at batch return. Geometry is known and food is locally observed; projected food remains a hypothesis.

The common kernel, runtime, bridge and prior domains are unchanged. New implementation is under anticipatory_agents/navigation_resource_*.py; the domain registers explicitly as navigation-resource. See docs/V015_PROTOCOL.md, docs/V015_CONTROLLER.txt and docs/V015_IMPLEMENTATION_CONTRACT.md for the exact public and research contracts. The shared organization view retains historical operation labels; cycle is the sole accepted action here.

## Reproduce from the extracted project directory

Core study code uses Python's standard library. Plot generation additionally uses Matplotlib. The checked environment used Python3.12. The release contains outputs, so plotting is optional for reading them.

```bash
python3 -m unittest discover -s tests -p '*navigation*.py' -q
python3 -m studies.navigation_v015 verify
python3 -m studies.navigation_v015 replay --session runs/v015/session-786a6f380f
python3 -m studies.navigation_v015 replay --session runs/v015/session-06180f70a1
python3 -m studies.navigation_v015 replay --session runs/v015/session-a4459808ab
python3 -m studies.navigation_v015 replay --session runs/v015/session-e09a149ba3
```

Regenerate postrun outputs from the preserved recordings:

```bash
python3 -m studies.navigation_v015_baselines --output results/v015/navigation-v0.15-baselines.json
python3 scripts/report_navigation_v015.py
python3 scripts/probe_navigation_v015_batch.py
python3 scripts/plot_navigation_v015.py
python3 scripts/build_navigation_v015_inline.py --output results/v015/replay-fragment.html
python3 scripts/build_navigation_v015_report.py
```

The inline builder produces a fragment for the conversation renderer; the standalone report provides complete document styling. Creating a new live replication requires a separate study identity and fresh contexts. Do not overwrite or reinitialize the retained frozen population. The freeze/initialize entry points deliberately reject an existing freeze or population.

## Evidence map

| Location | Contents |
|---|---|
| experiments/navigation_v015_freeze.json | Prospective hashes of implementation, evaluator, baselines, tests and protocol |
| runs/v015/study.json | Four-condition population and opaque session mapping |
| runs/v015/session-*/responses | Every live controller response |
| runs/v015/session-*/transcript | Exact requests, submitted bytes and results, including any rejected attempts |
| runs/v015/session-*/public | Owned models, plans, observations and public state |
| runs/v015/session-*/private | Simulator truth, initial/final state and private evaluator view |
| results/v015/navigation-v0.15-evidence.json | Verified aggregation and 41 replay frames |
| results/v015/navigation-v0.15-baselines.json | All180 deterministic comparison/control rows |
| results/v015/navigation-v0.15-batch-counterfactual.json | Post hoc local batch-length intervention, separate from live population |
| docs/V015_PRELIVE_REVIEW.md | Defects resolved and gates before live creation |
| docs/V015_POSTRUN_REVIEW.md | Independent audit and interpretation boundaries |
| VALIDATION.json / MANIFEST.json | Final relocation checks and source inventory |

## Scope

Four descriptive trajectories do not establish reliability, confidence calibration or a general advantage over reactive behavior. Known geometry, exact localization, renewable food and deterministic terrain costs are strong simplifications. The fixed cycle fee measures affordability, not host computation duration. Food-projection shadows show preparation influence, not a causal episode-level benefit. The access boundary for live controllers is cooperative, not an operating-system security sandbox.
