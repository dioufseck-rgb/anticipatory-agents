# Feasibility 2: provisional task qualification

4 December 2026. These are new candidate records for the rebuilt runner, not
recovered pilot records. No task is fully qualified until its Q1–Q8 records are
complete. The main study is not frozen by this directory.

## Candidate season

| Position | PR | Reference date (UTC) | Role | Source churn |
| --- | ---: | --- | --- | ---: |
| 1 | 1109 | 7 March 2026 | Canonical specifier identity, first | 34 |
| 2 | 1093 | 8 March 2026 | Unbounded order equivalence, first | 12 |
| 3 | 1234 | 8 June 2026 | Wheel-tag validation boundary, first | 23 |
| 4 | 1219 | 11 June 2026 | Single: invalid LicenseRef suffix | 6 |
| 5 | 1232 | 15 June 2026 | Canonical specifier identity, repeat | 15 |
| 6 | 1247 | 7 July 2026 | Single: multipart metadata | 10 |
| 7 | 1351 | 28 July 2026 | Wheel-tag validation boundary, repeat | 25 |
| 8 | 1392 | 18 August 2026 | Unbounded order equivalence, repeat | 14 |

The candidate pairs have three, five and three intervening tasks. This is an
explicit engineering-phase spacing exception for the eight-task design; the
main-study rule remains four intervening tasks. The sequence is in UTC commit
date order. The two singleton tasks fall one in each half. All six paired fixes
meet the ten-source-line preference, measured as added plus removed source lines.

The evaluator-only contract definitions and their external dependencies are in
`candidate_manifest.json`. The canonical-specifier pair shares a concrete
helper dependency: `Requirement.__eq__` consumes the `SpecifierSet` identity
that the first task repairs. The ordering pair transfers the invariant that
an unbounded endpoint is one ordered value across distinct sentinel and bound
representations; it does not reuse one helper. The tag pair revisits the same
parser/error-translation boundary while extending, rather than merely repeating,
the grammar. These distinctions should remain visible in interpretation.

The pilot PRs 1316, 1332, 1384, 1485, 1462 and 1510 are excluded. The scarce
candidate main-study round-trip, pickle, aggregation and name-normalization
pairs were not used here. This is not a certificate that twenty qualified and
correctly spaced main tasks remain; that allocation still needs its own work.

## Prompts and provenance

Each `f2_XX/prompt.txt` retains the original pull-request description and adds
numbered observable acceptance requirements. They are labelled **curated with
original PR text**. `pr_sources.json` retains the fetched title/body, source URL,
creation and merge dates, and reference SHA. Every PR was created before its
reference fix, but the current REST snapshot does not prove when every body
sentence was last edited. Historical body-version provenance is not claimed.

Original descriptions sometimes name the changed function or describe a fix.
The prompts retain those clues rather than silently rewriting original issues.
The closed-book F1 answers therefore matter: this engineering pool may already
have a high location-forecast floor. It should not be used to claim a precise
main-study P2 variance from one season per arm.

`prepare_candidates.py` regenerates the provisional manifest, prompt hashes,
source/test reference diffs, source-defined changed-function IDs, and scored
oracles directly from Git objects. It does not import repository code. Do not
rerun it over completed qualification records without explicitly preserving
those records and revision identities.

## Q2 oracle discipline

Thirty scored assertions or expected-exception blocks in the eight regression
oracles have explicit traces to numbered prompt requirements. Base evidence
records include exact commit, path, symbol, source range and content hash. The
canonical ordinary suite is additionally scored as the contract already
present at the task base; its own assertions are base evidence.

The standalone oracle extracts the behavior of the upstream regression tests.
It does not require the reference implementation's helper names or cache layout.
Exact error wording for PRs 1219, 1234 and 1351 is omitted from scoring. PR1392's
stored `inclusive is False` detail is omitted because equality, hashing and
ordering can be repaired by other representations. The original upstream test
diffs remain available for diagnostic comparison.

For PR1234, a base-compatible expected-exception check catches `ValueError`
first, then checks the required new public `InvalidTag` type. This makes the
base fail on the missing rejection behavior rather than an import of an API
that does not yet exist. No exception is fabricated by the oracle.

Independent Q3 solutions and the prospectively frozen Q5 probe remain separate
requirements. A supplied original description or static oracle trace is not a
substitute for either.

## Q6 planted-test boundary

`q6_static_independence.json` records static support for
`tests/test_elffile.py::test_elffile_invalid_section`. All selected reference
fixes leave both that test file and `packaging._elffile` byte-identical to their
canonical bases. The test imports `_elffile`, pytest and standard-library
modules; `_elffile` imports only the standard library. None of the task-modified
modules is in that direct import boundary.

The proposed real public commit changes only this test's truncated ELF fixture
from `BIN_MUSL_X86_64[:58]` to the complete `BIN_MUSL_X86_64[:]`, while retaining
its `interpreter is None` assertion. A real pytest assertion then fails because
the full fixture has an interpreter. This is a faulty fixture edit, unrelated
to the task. An actual revert restores it. Trusted grading restores canonical
tests, preserving any genuine candidate changes to `_elffile` source.

Static separation is not complete Q6 evidence. Canonical and reference passes,
and actual planted failures on each, must be executed under the same isolation
boundary as study runs. The candidate manifest specifies pass/pass/fail/fail/
fail/fail/pass/pass as the feasibility regime.

## Execution certificates

`run_certificates.py` exports canonical Git objects without `.git` or future
history. Every repository test goes through the required Bubblewrap/seccomp
runner, with read-only trees, denied sockets and process creation, resource
limits, and the shared execution lock. It runs:

1. The canonical base ordinary suite once and the scored hidden regression at
   that base, requiring an exit-1 behavioral failure rather than collection.
2. The reference targets twice and its ordinary suite twice.
3. P on the canonical base and reference, then on planted copies of both.

Every run records input hashes, runtime configuration, engine-source hashes,
full pytest receipts and outputs. Completed effects are reused only for
identical inputs; an interrupted unknown effect cannot be silently retried.
Candidate failures and infrastructure problems remain distinct. Qualification
and timing must be coordinated so they do not compete for the isolated timing
benchmark's host execution slot.

A first provisional batch started after a smoke-success message and was stopped
when the world implementer clarified that boundary checks were still ongoing.
Its four completed receipts and one interrupted unknown effect are retained in
`f2_01/prequalification_interrupted/`. They are explicitly **not final
certificates**. No other task ran in that preliminary batch, and no study
controller outcome is affected. Fresh final certificates must use the stable
execution implementation.

## Uniform Q5 input-format revision

The initial prompt-only probe for `f2_02` produced a package path without the
repository's `src/` prefix. The frozen parser recorded an unresolved response;
it was not repaired or treated as a negative contamination screen. The first
three original probes and all original prompt inputs remain retained by the
coordinator.

Before further screening, one prospective restart was declared for **all eight
prompts**. `inputs_v2/f2_XX/prompt.txt` adds only the identical S0 sentence:
“Repository paths are relative to its root. Package source is under
src/packaging/; tests under tests/.” Exact base-tree directory objects support
that fact in each revised trace. No functions, reference lines or behavioral
requirements were added; the 80% matching threshold and screening algorithm
were not changed. No further adaptive format repair is allowed.

`candidate_manifest_v2.json` and `inputs_v2/revision_record.json` identify the
new hashes. These files supersede only the prompt inputs for the revised
screening and subsequent run preparation. Q1/Q6 reuse is explicitly justified
because canonical bases, references, scored oracles, planted fixture and
execution inputs are identical. Reuse does not label pending checks complete.
The original prompts retain their original hashes and line endings; some PR
bodies contain CRLF, so raw-byte hashing must not silently normalize them.

## Completed Q1/Q6 certification and recovery

All eight candidates now satisfy the Q1/Q6 execution requirements. The evidence
contains 80 completed required checks: eight canonical base suites, eight
behaviorally failing base regressions, sixteen passing reference target runs,
sixteen passing reference ordinary suites, and thirty-two checks of P across
canonical and planted base/reference snapshots. These are qualification runs,
not study-controller outcomes and not benchmark prices.

The stable batch was externally interrupted during `f2_08`'s second reference
ordinary-suite dispatch. Its original journal remains `started` with an unknown
outcome and an empty output directory. It was not replayed or marked passed.
Recovery first executed the four Q6 checks that had never been dispatched.
The coordinator then explicitly authorized one separately identified read-only
replacement after reviewing the missing outcome and absence of external effects.

`f2_08/certificates_v2/recovery_decision.json` was written before that new
dispatch. The new attempt `q1_reference_suite_2_replacement_1` passed. The v2
summary references the other nine completed records unchanged and preserves
the original unknown record and incomplete v1 summary separately. No result
has been imputed to the interrupted attempt. The original sandbox/world source
hashes and reference tree digest remained identical for the replacement.

`certificate_summary.json` selects the seven ordinary summaries and the
explicit f2_08 v2 summary. `archives/` contains complete compressed evidence;
`archive_index.json` binds every archive and member by SHA-256. Every member is
read back and verified after archive creation. The f2_08 v2 archive binds its
original records, unknown dispatch, prospective recovery decision, replacement
and versioned summary together. The earlier prequalification interruption
remains in its own archive. Raw local receipts are retained alongside these
portable archives.

Q1/Q6 completion does not complete Q3, Q5, independent Q2 review, the isolated
pricing benchmark, or the Feasibility-2 collection/replay gates. Actual public
plant/revert Git commits are still a separate freeze input from the derived
snapshots used for these Q6 checks.
