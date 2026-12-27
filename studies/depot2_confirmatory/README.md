# Matched-safeguard confirmatory study

Read [the prospective protocol](../../docs/DEPOT2_CONFIRMATORY_PROTOCOL.md) before running. This package adds offline orchestration while preserving the six numerical `depot2_rebuild` modules. It has no provider or paid-call entry point. Results belong in new directories; existing run directories are never reused.

From the repository root, install the pinned reconstruction dependencies:

```sh
python -m pip install -r studies/depot2_rebuild/requirements.txt
```

The environment used for initial qualification is Python 3.12.16, NumPy 2.3.5, Numba 0.68.1, and PyPDEVS 2.4.2. PyPDEVS is installed from the vendored wheel named `pypdevs-2.4.2-py3-none-any.whl`. Its distribution name is `PyPDEVS`; the initial run's optional provenance lookup uses `PythonPDEVS` and can report `not_available` despite the correctly installed package. Dependency pins and a separate environment receipt establish its actual version.

Restore the inherited history and frozen setting from the existing verified archive if they are absent:

```sh
python -m studies.depot2_rebuild.archive unpack --root results/depot2-rebuild
python -m unittest discover -s tests -p 'test_depot2_confirmatory*.py' -v
```

The three study stages are separate so the selected coefficients and all scientific inputs can be reviewed and frozen before fresh evaluation:

```sh
python -m studies.depot2_confirmatory.experiment prepare --out results/depot2-confirmatory/prepare-001
python -m studies.depot2_confirmatory.experiment freeze --prepared results/depot2-confirmatory/prepare-001 --out results/depot2-confirmatory/freeze-001
python -m studies.depot2_confirmatory.experiment evaluate --prepared results/depot2-confirmatory/prepare-001 --frozen results/depot2-confirmatory/freeze-001 --out results/depot2-confirmatory/evaluation-001 --workers 4
python -m scripts.audit_depot2_preparation results/depot2-confirmatory/prepare-001
python -m scripts.audit_depot2_confirmatory --prepared results/depot2-confirmatory/prepare-001 --frozen results/depot2-confirmatory/freeze-001 --evaluation results/depot2-confirmatory/evaluation-001
```

Preparation writes its plan before native tuning and retains every candidate path. Evaluation writes a prospective plan, incremental attempt ledger, individual episode receipts, and compressed trajectories. Summary inference requires complete accounting. A worker fault with unknown work preserves the recoverable prefix and stops final inference; do not silently retry or discard that run. Primary and secondary inference rules are in the protocol and frozen design.

The inherited archive utility supports a different result root. After the run and audit are complete, its `pack` command creates new archive chunks and a SHA-256 manifest without deleting the originals:

```sh
python -m studies.depot2_rebuild.archive pack --root results/depot2-confirmatory --include "evaluation-*/*-114*-*.json" --include "prepare-*/train-*.json"
python -m studies.depot2_rebuild.archive verify --root results/depot2-confirmatory
```

The utility includes every compressed trajectory, large JSON file, and the explicitly selected per-episode and training receipts; smaller JSON receipts and plans remain ordinary files and must also be retained. Publication should retain both these ordinary files and the complete `trace_archives` directory. Run `unpack` with the same root after a checkout to restore archived members, then verify the scientific freeze and rerun the evidence audit. The utility refuses a conflicting existing file or archive hash, rather than overwriting it.
