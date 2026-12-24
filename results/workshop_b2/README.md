# B2 engineering qualification

No live LLM calls. These results exercise supplied implementations and deliberately defective fixtures.

- Public mechanism checks: 9/9.
- Independent generated state comparisons: 862/862.
- Known defective models rejected: 6/6.
- Conditional tree demonstration: 45 nodes.

| Deliberate defect | Public checks detecting it |
| --- | --- |
| restart_processing | mid_processing, simultaneous_completions |
| ignore_rework | inspection_failure |
| ignore_action | setup, technician_exclusion, processing_retains_machine, unreleased, inspection_failure, successful_release, inspection_prerequisite |
| early_release | mid_processing, simultaneous_completions, inspection_failure, successful_release |
| free_technician_early | setup |
| lose_simultaneous_event | simultaneous_completions |

The reference holds two jobs on their machines when processing completes simultaneously at minute 5. Inspecting A through minute 6 yields either an idle machine with A complete (pass), or an occupied machine in rework through minute 8 (fail). The tree retains both conditional outcomes.

The test suite additionally checks snapshot continuity, input immutability, non-preemptive commitments, sandbox execution, rejection of a formula-only candidate, and a three-build lifecycle using an explicitly supplied offline fixture. No fixture is counted as LLM evidence.

The budgeted tree has unvalued truncated leaves; it does not establish an optimal policy or a decision-cost advantage. See [the protocol](../../docs/MODEL_BUILD_B2.md).
