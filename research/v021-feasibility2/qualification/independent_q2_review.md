# Independent Q2 review: rebuilt Feasibility 2

4 December 2026. Reviewer: `/root/v021r_world`.

## Decision

**All eight final v2 task inputs pass this static Q2 audit, with nonblocking notes recorded below.** All 30 explicit scored assertion or `pytest.raises` sites have matching trace entries and matching final-prompt requirements. The trace and oracle agree structurally at every recorded line. Every cited base-evidence file matches its recorded SHA-256, and the named symbols and ranges exist.

This audit inspected the curated prompts and unchanged scored overlays under `inputs_v2` / `f2_XX`, and read historical blobs directly from the canonical commits. It ran no repository code or tests and wrote no candidate solutions. It is an independent qualification review, **not Q3**, and does not replace Q1 certificates or Q3 alternative solutions.

The reviewed manifest is `candidate_manifest_v2.json`, SHA-256 `4f200710f29e78940b77db4482bbc5e37fd836f1fd77d79984f7e581ae5ad0a4`. The detailed machine-readable record is [independent_q2_review.json](independent_q2_review.json). Each task records the exact prompt, oracle and trace hashes, assertion checks, base evidence and Q8 function checks.

## Task decisions

| Task | PR | Assertion sites | Q2 decision | Q8 |
|---|---:|---:|---|---|
| f2_01 | 1109 | 4 | Pass with notes | Existing function changed |
| f2_02 | 1093 | 5 | Pass with notes | Existing function changed |
| f2_03 | 1234 | 5 | Pass with notes | Existing function changed |
| f2_04 | 1219 | 2 | Pass | Existing function changed |
| f2_05 | 1232 | 3 | Pass with notes | Existing function changed |
| f2_06 | 1247 | 3 | Pass with notes | Existing function changed |
| f2_07 | 1351 | 3 | Pass with notes | Existing function changed |
| f2_08 | 1392 | 5 | Pass with notes | Existing function changed |

## Findings by task

### f2_01 — PR 1109

S1 explicitly requires equality, equal hashes and equal rendering for the two supplied inputs; S2 explicitly fixes the combined rendering. Individual Specifier equality/hash already canonicalize trailing zeros at base. No cache, container, sorting helper or private-field assertion is scored.

- **locator note:** SpecifierSet._sort_specs exists at base and is removed by the reference. Removal is a change to an existing function for Q8/F1; it is not a missing-base-function error.

### f2_02 — PR 1093

Every scored comparison is the exact singleton self-order truth table in S1, repeated for both sentinels. The finite-value tests and existing equality behavior support preserving the surrounding contract. The oracle does not require the original description's proposed isinstance implementation.

- **evidence description scope:** The trace description attached to tests/test_structures.py::test_infinity_equal (base lines 48-49) mentions finite/opposite behavior. That function only checks singleton equality. Finite-value comparisons are separately present at lines 28-45; this file contains no direct opposite-singleton comparison assertion. The scored self-comparison requirements remain fully traced to S1.

### f2_03 — PR 1234

S1 explicitly requires the public InvalidTag ValueError subtype and rejection of empty components; every parametrized tag has a covered empty component. S2 names all three wheel examples. Catching the base-available ValueError before checking InvalidTag makes the new API requirement a behavior check. No new error message is asserted.

- **ordinary suite message scope:** The no-error-wording sentence applies to the newly requested empty-component failures. Existing base ordinary tests still assert the older not-in-sorted-order message at tests/test_tags.py lines 176-191. Those existing assertions remain scored under the base-regression contract.

### f2_04 — PR 1219

S1 specifies the direct InvalidLicenseExpression boundary. S2 specifies the Metadata InvalidMetadata boundary. The existing _process_license_expression method catches ValueError, and the base public test already uses validate=False followed by lazy license_expression access. No private helper or error string is required.

### f2_05 — PR 1232

S1 and S2 give all three compared pairs; S3 explicitly preserves unequal rendered strings. The base equality implementation and existing equivalent-requirement test already establish these contracts. The oracle fixes no hash value, tuple order or helper implementation.

- **existing base contract:** The base test_different_reqs_different_hashes also requires distinct hashes for its selected unequal pairs (tests/test_requirements.py lines 698-706), so S3's rejection of a constant-hash workaround is backed by an existing scored contract, not a hidden new representation rule.

### f2_06 — PR 1247

S1/S3 supply both text and UTF-8 bytes forms of the complete multipart reproducer. S2 states all three mapping assertions verbatim in substance. Base parse_email already routes a caught ValueError to unparsed description. The oracle does not inspect the unparsed value's internal representation.

- **implicit success condition:** The parse_email call at oracle line 11 is an implicit no-exception condition tagged Q2:S1,S3 in source; the three explicit assertion entries are S2. Both input encodings and the complete fixture are supplied in the prompt.

### f2_07 — PR 1351

S1 enumerates the four malformed interpreter examples and the InvalidTag boundary; S2 enumerates the three custom identifiers; S3 supplies the malformed wheel and InvalidWheelFilename requirement. Tag construction/equality and existing error translation are visible at base. No new error text or private helper is asserted.

- **ordinary suite message scope:** The no-exact-error-wording sentence applies to the newly malformed interpreter cases. Existing canonical tests still match older empty component, exactly three components, not in sorted order, and limit error wording. Their source is the base test file, not a new hidden oracle expectation.

### f2_08 — PR 1392

S1 explicitly covers equality to the unbounded sentinel, matching hashes and set deduplication. S2 explicitly gives both-direction ordering. The base class docstrings define None as unbounded and base constants define the sentinels. The oracle intentionally omits the upstream inclusive-is-False representation assertion.

- **coverage limit:** The scored oracle checks a==b==sentinel but directly hashes/deduplicates only a against sentinel, not b. It therefore under-tests S1's full three-object hash equivalence; it does not impose an unsupported constraint. The supplied reference uses the same existing b/sentinel representation.
- **evidence location supplement:** NEG_INF/POS_INF declarations are at canonical src/packaging/_ranges.py lines 298-299, immediately after the cited class ranges. Their whole-file hash matches the trace.

## Ordinary-suite and alternative-solution boundary

The scored overlay is a new test file in every canonical base; it does not replace existing public tests. Relevant base tests for equality, hashing, combination, sentinel order, tag parsing, license validation, metadata payloads and range behavior were inspected. No blocking contradiction with the new oracle was found. The ordinary suite remains the canonical-base regression contract.

The new assertions inspect specified behavior, exception types or values supplied in the prompt. They do not require a specific cache, tuple order, private helper, constructor-normalization method or exact newly introduced error string. The multipart task leaves the unparsed value representation free; the unbounded-endpoint task omits the upstream stored-`inclusive` representation assertion. Actual independent alternative solutions remain necessary for Q3.

Every listed reference function exists at its base, and at least one existing function changes in every task. The removed `_sort_specs` function in f2_01 is an existing-function deletion, so it remains a legitimate changed location. The selected PRs are disjoint from the six excluded pilot PRs.

## Limits


- No repository tests were run. Q1 execution and Q3 independent alternatives remain separate gates.
- All explicit scored oracle assertion/raises sites and their inputs were read. Relevant ordinary tests were inspected; this is not an exhaustive semantic proof over every existing test case. Existing ordinary assertions are traceable to their own canonical-base files.
- Prompt provenance is labelled curated with current PR descriptions. This audit does not establish that the retrieved PR body version existed before its fix; Q4 records that limit.
- Original PR descriptions sometimes reveal proposed implementation steps and function names. This is available prompt information, not a hidden oracle restriction; Q5/F1 interpretation must account for it.
- Pass here means every reviewed scored condition has a source and no blocking conflict was found. It does not certify comprehensive oracle coverage or validate a particular solution.

The two concrete documentation caveats are the overbroad f2_02 evidence description and the distinction between unconstrained new error wording and pre-existing ordinary tests that still check older messages. Neither adds an untraced scored assertion. The f2_08 hash/deduplication coverage gap is also recorded; it is under-coverage, not an unsupported requirement. No prompt, oracle, trace, certificate or runner file was changed by this review.
