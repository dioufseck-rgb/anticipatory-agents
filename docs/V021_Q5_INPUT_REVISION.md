# Closed-book input revision before feasibility collection

4 December 2026. No live feasibility season has started.

The first three prompt-only probes are retained under `research/v021-feasibility2/q5`.
The first was a valid negative screen. The second named `packaging/_structures.py`
instead of the repository-root path `src/packaging/_structures.py`; the frozen
patch parser correctly marked that response unresolved rather than treating an
unapplicable patch as a valid negative screen. No completed response is edited.

The repository domain sheet already uses `src/packaging/...` in its function-ID
examples. To give the closed-book question the same naming convention, every
one of the eight candidate prompts now receives the identical sentence:

> Repository paths are relative to its root. Package source is under
> `src/packaging/`; tests are under `tests/`.

These are separate v2 prompt files. The historical source trees support this
layout. No function names, reference source, new behavior, test outcomes or
oracle assertions are added. Original PR text, requirements S1 onward, scored
oracles, base commits and reference commits are unchanged. Q1/Q6 certificates
therefore retain their original input records and apply to the same code/test
identities; Q2 separately checks the v2 prompt trace. Q3 has not begun.

Screening is restarted uniformly for all eight v2 prompts in fresh contexts,
with one probe per v2 prompt. This is the only input-format restart. The
existing-function equality rule, 80% added-line threshold, token normalization
and screening implementation remain unchanged at commit
`a3d5917d0bb06dd9039a060b29834ced690dbc64`. The earlier outcomes are not substituted
for the v2 baseline and are not deleted. Further invalid v2 responses remain
unresolved and block qualification; there is no per-task repair or adaptive
extra probe.

This revision addresses a known measurement-input ambiguity. It is recorded
before any v2 probe, rather than being represented as part of the original
prospective input. It does not establish that any task was unseen in training.
