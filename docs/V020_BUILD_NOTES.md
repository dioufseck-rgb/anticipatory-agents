# v0.20 build notes

Date: 3 December 2026. Built against commit `0d9c5fb` (v0.19). No frozen v0.19
file was modified. Nothing here has been frozen and no live decision was made.

## What was added

| Path | Purpose |
| --- | --- |
| `anticipatory_agents/navigation_twomodel_cases.py` | The fourteen worlds, the three cohorts and the construction certificate |
| `anticipatory_agents/navigation_twomodel_agent.py` | Wrapper that reuses the v0.19 fork handlers and runs the tour per cohort |
| `anticipatory_agents/navigation_twomodel_registration.py` | Bridge domain `navigation-twomodel` |
| `studies/navigation_v020_baselines.py` | Seven policies, including `count_prior_cost` and `two_model_projector` |
| `studies/navigation_v020.py` | Freeze, verify, initialize, step, view and replay, derived from the v0.19 driver |
| `experiments/navigation_v020_twomodel_spec.json` | 28 assignments over 14 worlds, shuffled with a fixed seed |
| `experiments/navigation_v020_baseline_predictions.json` | 98 predictions written before the rollout |
| `docs/V020_TWOMODEL_PROTOCOL.md` | Draft prospective protocol |
| `docs/V020_TWOMODEL_CONTROLLER.txt` | The v0.19 controller text with the module name changed |
| `docs/V020_TWOMODEL_ACTOR_LAUNCH.txt` | The v0.19 launch text with the module name changed |
| `tests/test_navigation_v020.py` | Construction, handoff, information boundary and baselines |
| `tests/test_navigation_v020_bridge.py` | Three saved sessions through the file bridge, with exact replay |

## What was verified

```bash
python -m unittest discover -s tests -p 'test_navigation_v020*.py'
python -m studies.navigation_v020_baselines --output /tmp/v020-baselines.json
python -m unittest discover -s tests -p '*navigation*.py' -q
python -m studies.navigation_v019 verify
```

- All 98 baseline predictions matched their native rollouts on the first run.
- The full navigation suite passes with the new tests included.
- The v0.19 freeze still verifies.

## What is not built

- The evaluator and collector for the six primary measures.
- Public-surface preflight audits across hidden twins after the handoff.
- The design review, the freeze file and any live session.
- The paired replay film.

`python -m studies.navigation_v020 initialize` refuses to run until
`freeze` has written `experiments/navigation_v020_twomodel_freeze.json`.

## Design choices worth reviewing before the freeze

- The rough cells sit at the start of the arm, inside the reversible stretch.
  This lets an untested cost be probed cheaply. Rough cells beyond the retreat
  frontier would test prospective use of the cost alone, with no second chance.
- The weaker marker has one success in five, so the supported choice at cost
  145 is to stop. A weaker marker above the break-even would make the plain
  arm the supported alternative and would need lower stakes or new histories.
- The recorded cohort leaves the owned execution model at its prior while the
  receipts show the cost. This mixes two questions: noticing evidence in the
  record, and using the cost in the choice. The adopted cohort isolates the
  second.
- The controller text adds nothing about rough terrain. The inherited packet
  contract already states the bounds, the provisional prior and `learn_costs`.
