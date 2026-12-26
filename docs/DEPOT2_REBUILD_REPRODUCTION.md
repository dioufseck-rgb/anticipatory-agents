# Reproduce the frozen Depot-2 reconstruction

First restore packed full summaries and trajectories after cloning with `python -m studies.depot2_rebuild.archive unpack`. The manifests verify exact bytes; originals remain in the working checkout.

Use the repository root and the dependencies in `studies/depot2_rebuild/requirements.txt`. These commands are offline: no model provider, credentials or live stage is involved. Every output directory must be new. A complete reproduction reruns the development matrix, evaluation and diagnostics; it does not overwrite the retained evidence.

The wrapper checks all six numerical modules against the retained development source freeze **before** each stage. Input preparation, development and evaluation manifests must carry that same freeze. A mismatch stops before a stage creates outputs or simulates anything. Existing low-level entry points remain unchanged; use this wrapper for the complete protocol, including the otherwise separate tuning-horizon amendment.

## Full reproduction

```bash
python -m studies.depot2_rebuild.reproduce all --out results/depot2-rebuild/reproduction-001
```

This generates original preparation, the 104-week synthetic amendment, all 30 development settings, fresh evaluation, both main archive audits, same-state diagnosis, and the finite-cycle self-model study and replay audit. Diagnosis precedes the self-model stage. The wrapper does not publish or start a live experiment. It uses the existing source freeze as an implementation anchor; it recomputes development selection on the declared development seeds.

To use an explicitly selected implementation anchor, add `--reference-freeze path/to/FROZEN_SETTING.json`. The anchor must contain the complete six-file hash map, and current numerical sources must match it exactly.

## Reproduce only the preparation amendment

```bash
python -m studies.depot2_rebuild.reproduce amend --prepared results/depot2-rebuild/prepare-001 --out results/depot2-rebuild/prepare-002-reproduction
```

The original preparation supplies 208 historical native weeks and 4,778 native tuning weeks: 1,107 for fixed actions and 3,671 for the rule. The amendment reads and reuses these records. It does not call a native episode or recreate the historical/trial trajectories.

Only the initial synthetic tuning is rerun: the same 18 rule settings, seeds 54000 and 54001, now at 104 weeks. This adds 3,744 simulated weeks. The original 52-week attempt remains in `original_synthetic_tuning_52` and remains charged at 1,872 simulated weeks. The resulting ledger therefore contains 4,986 unique native weeks, zero additional native weeks for the amendment, and 5,616 total initial synthetic weeks. Copied historical records do not count as new operating experience.

`AMENDMENT_PLAN.json` is written before tuning, and the original inputs are checked again before completion. `EXPERIENCE_LEDGER.json` makes reuse and cumulative synthetic computation explicit. `REPRODUCTION_RECEIPT.json` records source/input hashes and output hashes. Native trajectory files remain in the original archive identified by the amendment; they are not duplicated.

Validation reran the amendment in a temporary directory with native episode/world entry points blocked. All 18 grid rows and all 36 paired synthetic scores matched the retained `prepare-002` values exactly; the initial model, historical summaries, native tuning evidence and selected coefficients also matched. Five guard tests passed. The validation's additional 3,744 synthetic weeks are separate verification computation, recorded in `results/depot2-rebuild/amendment-reproduction-check.json`; they are not silently counted as new scientific tuning evidence.

## Individual stages

```bash
python -m studies.depot2_rebuild.reproduce prepare --out results/depot2-rebuild/reproduction-prepare
python -m studies.depot2_rebuild.reproduce development --prepared results/depot2-rebuild/prepare-001 --out results/depot2-rebuild/reproduction-development
python -m studies.depot2_rebuild.reproduce evaluate --prepared results/depot2-rebuild/prepare-002 --frozen results/depot2-rebuild/development-001 --out results/depot2-rebuild/reproduction-evaluation
python -m studies.depot2_rebuild.reproduce diagnose --prepared results/depot2-rebuild/prepare-002 --evaluated results/depot2-rebuild/evaluation-001 --out results/depot2-rebuild/reproduction-diagnosis
python -m studies.depot2_rebuild.reproduce self --prepared results/depot2-rebuild/prepare-002 --frozen results/depot2-rebuild/development-001 --out results/depot2-rebuild/reproduction-self
```

Each command is independent and uses the explicitly named retained inputs. An individual stage does not automatically run the later audits; the full reproduction command does. The historical original Depot-2 implementation remains unavailable: these commands reproduce the declared reconstruction, not the original reports.
