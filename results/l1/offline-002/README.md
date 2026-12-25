# L1 stable reuse — offline integration check

25 December 2026. This is an engineering result, not an LLM performance experiment.

A supplied, source-reviewed native PythonPDEVS workshop model passed the nine public admission checks. The reuse process then loaded the artifact once and used it for **three fresh operations and 29 nontrivial decision sessions**. Every operation completed under the same source hash. The selector was scripted; there were **zero LLM/API calls**.

| Operation | Decision sessions | Realized workshop cost |
|---|---:|---:|
| 1 | 8 | 6 |
| 2 | 11 | 21 |
| 3 | 10 | 13 |

These costs check that operations execute, not whether assistance improves performance. No paired direct arm was run. Neither construction savings nor break-even is estimated.

`summary.json` records artifact identity, operation completion, and cumulative accounting. `admission.json` records the hash-bound source review and public behavior results. `freeze.json` records the code hashes, dependency version, and deterministic integration seeds. Reproduction instructions in the protocol were corrected after this run to include the SDK needed by the separate mocked-builder regression tests; execution code did not change.

The framework also checks artifact tampering, isolated snapshot rollouts, rejected admissions, candidate transition invocation, and cumulative costs including later repairs. A paid builder integration, paired lifetime runner, and structural migration are still required; see the protocol.

Initial regression attempts exposed environment setup issues: PythonPDEVS installed in the user site was invisible to isolated worker processes, and the fresh environment lacked OpenAI package metadata used by mocked tests. Installing dependencies in a virtual environment resolved these without changing experiment behavior.

Validation: `python -m pytest -q tests/model_lifetime_l1 tests/experiment_design_ed1 tests/workshop_b2` passed **75 tests and 6 subtests**. One third-party pytest deprecation warning remained. `git diff --check` passed.
