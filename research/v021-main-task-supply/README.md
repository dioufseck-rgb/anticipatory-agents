# Packaging task supply for the v0.21 main-study specification

Static screening, 4 December 2026. No project code, tests, closed-book probes or
alternative solutions were executed. No task is declared Q1–Q8 qualified.

## Scope and reproducible inventory

The inspected upstream checkout is `pypa/packaging` at
`1eb66ee0a5259a2f6ffb23735bf9a6757abc1e7b`, with a clean working tree.
The inventory includes non-merge commits whose **committer timestamp in UTC**
falls between 1 January and 2 December 2026 inclusive and which change both
`src/packaging/` and `tests/`. Author timestamps are retained separately;
they are not interchangeable with committer timestamps or topological order.

`inventory_packaging.py` reads Git objects and parses source with Python's AST.
It never imports the upstream package or executes tests. Regenerate with:

```bash
python inventory_packaging.py /path/to/packaging --output /path/to/output
```

`static_inventory.json` contains exact base/fix hashes, both dates, pull request
number, source/test/other paths, source churn, existing source-defined functions
changed, newly added functions, parse errors, appendix labels and pilot exclusion.
`static_inventory.csv` provides a compact view; `static_summary.json` has counts.

Source churn means **added plus deleted source lines**, including imports,
comments and blank lines. It is not a count of executable or semantically
changed lines. Function identity is `path::qualname`. Signatures and function
decorators are included. Changes inside a nested function may mark both that
function and its enclosing function. Repeated qualified names, including
property accessors and overloads, are grouped in source order.

Class decorators, class-level assignments and module-level constants are
outside this literal source-function comparison. A changed class decorator can
alter runtime-generated methods without modifying an existing function's source.
The screen therefore establishes source-level support for Q8; it is not a full
semantic analysis of runtime methods. Parse errors prevent a positive flag.
No parse errors occurred in this inventory.

## Counts

| Window | Source-and-test commits | Subjects beginning with “fix” | Of those, churn ≥10 | Non-pilot fixes with churn ≥10 and source-level Q8 support |
| --- | ---: | ---: | ---: | ---: |
| January–June | 81 | 38 | 26 | 20 |
| July–2 December | 97 | 52 | 25 | 21 |

“Fix” is a reproducible subject-prefix screen, not a GitHub issue-label claim.
The user's 38 older fixes and 26 larger older fixes reproduce under that
definition. The 97 later source/test commits exclude merges and use UTC
committer dates; counts made with another date or merge convention can differ.

Across the full window, 84 fix-prefixed source/test commits remain after
excluding the six pilot PRs. Seventy have source-level Q8 support; 41 also have
source churn ≥10. There is enough *raw quantity* for 28 disjoint tasks, but that
does not establish enough qualified recurring contract kinds or a legal
chronological allocation. Q1–Q6 may eliminate candidates, and the spacing and
single-task placement constraints must be checked on the final selected list.

## What Q8 does to the appendix

The following counts use only the user's appendix grouping, excluding pilot
PRs 1316, 1332, 1384, 1485, 1462 and 1510. Group names remain subject-derived
candidates, not accepted task-kind contracts.

| Appendix kind | Non-pilot candidates with source-level Q8 support | Of those, churn ≥10 |
| --- | ---: | ---: |
| Serialisation round trip | 2 | 1 |
| Pickle and copy state | 1 | 0 |
| Exception contract | 7 | 5 |
| Rejecting malformed input | 8 | 4 |
| Pre-release policy | 3 | 2 |
| Error aggregation | 4 | 3 |
| Normalisation | 4 | 2 |
| Explicitly empty inputs | 3 | 0 |
| Anchored filename patterns | 2 | 0 |

The most material reduction is the pickle/copy kind:

- [PR 1328](https://github.com/pypa/packaging/commit/1a9c4cb6b6aac7fb6137fcdc4f440af912d8d87f)
  adds `__reduce__` methods to `InvalidMetadata` and `CyclicDependencyGroup`.
  Neither method exists at the base; no existing source-defined function changes.
- [PR 1504](https://github.com/pypa/packaging/commit/46167dcdb1c8ae42c2dd72d3fdb91564be65a0db)
  adds `VersionRange.__reduce_ex__`, state conversion helpers and a restore
  function, plus imports. No existing source-defined function changes.
- [PR 1548](https://github.com/pypa/packaging/commit/f1c57155f97329b1723b3c088dd664f9294f3d25)
  adds a dataclass state helper and class decorators. Existing methods are not
  edited in source, although the decorator replaces generated runtime state
  behavior. Q8 and F1 must explicitly say whether such generated methods count;
  the inventory does not silently count them as edited source functions.

Likewise, regex-constant changes such as PRs 1345, 1379, 1430, 1341 and 1427
do not satisfy this source-function Q8 definition. The pilot's PR 1384 would
also fail it, independently of its required pilot exclusion.

Two larger older pickle candidates do have existing-function edits:

| PR | Commit | Churn | Existing function changes |
| --- | --- | ---: | --- |
| 1170 | `823b44ed1f904084a77ae3adf0ef130af6365f84` | 38 | `tags.py::Tag.__setstate__` |
| 1206 | `5c163f5382fb6cba408b7c42efb8a03ffa041f4b` | 53 | `requirements.py::Requirement.__getstate__`, `Requirement.__setstate__` |

Older pickle PRs 1163, 1168 and 1171 largely introduce new state methods and
do not supply existing-function edits under the same definition. Extending
the date window helps, but does not make every older pickle fix eligible.

## Contract-level checks on promising pairs

### Error aggregation

[PR 1302](https://github.com/pypa/packaging/commit/30824d9e3b33372a81af5e7a1d7e2ceb95e348c6)
collects an `InvalidRequirement` from one dependency-group item rather than
letting it escape and discard sibling errors.
[PR 1492](https://github.com/pypa/packaging/commit/31b2d0131910196c9ef494a6ce2d0b12354efad6)
preserves valid includes from a partly malformed group so that errors in those
included groups and cycles are still collected. Both use the project's
`packaging.errors` collection machinery outside the edited parse method.
“Independent invalid items and included groups remain visible in the final
aggregate” is a stronger candidate contract than the title “error aggregation.”
Exact message, ordering and de-duplication assertions still need Q2 traces.

### Name normalisation

[PR 1024](https://github.com/pypa/packaging/commit/1c09ddf30b79428c21aec180f52e10f6dedc1d8a)
normalizes every extra comparison rather than only the first. Its source edit
is in `markers.py`, while the added tests are in `test_requirements.py`.
[PR 1310](https://github.com/pypa/packaging/commit/4c663c9ef5e1ec4f64b01ea9a61c981890a56407)
normalizes membership literals so displayed form, equality and hashing stay
consistent with evaluation. Both depend on the external name-normalisation
contract and `canonicalize_name`, giving a concrete cross-function structure
that memory might carry.

In contrast, a generic “normalisation” label should not automatically combine
this with preserving case-distinct `LicenseRef` identifiers in PR 1412. That
may be a different contract despite a related title.

### Pre-release policy

PR 1306 has an explicit Q2 issue to resolve in its prompt: the base documentation
and an existing test deliberately allow mismatched pre-release policies in
`difference`; the fix changes the contract to reject them and revises that
existing test. The new requirement cannot be justified by claiming all base
evidence already says so. Use the pre-fix PR/issue text if it makes the requested
change explicit, or label and amend the curated prompt. The base helper
`_check_policy_compat` and other range operations provide related structure,
but do not erase the contradictory old `difference` contract.

### Public exception contracts

“Exception contract” also needs narrowing. Wrapping malformed marker strings
as the public error type (PR 1249) and deferring error-message formatting to
support subclasses (PR 1554) exercise distinct requirements. Their common
title alone does not prove a recurring kind.

PR 1450 is a potentially closer public-error pair for PR 1249, but the earlier
pilot screen found tests importing a new private depth constant absent at base.
Its Q1/Q2 setup needs explicit review before assuming a behavioral base failure.

## Allocation implications

Reserve scarce main-study pairs **before** spending candidates on Feasibility 2.
After pilot exclusion, the appendix round-trip pair is only PR 1213 (9 lines)
and PR 1356 (13 lines). Consuming either as a feasibility singleton loses that
particular main-study pair. The larger eligible pickle replacements also need
careful date spacing.

The date-spacing convention should be exact in the manifest: an index difference
of at least four means three intervening tasks, whereas four intervening tasks
requires a difference of at least five. Between round-trip PRs 1213 and 1356,
only three non-pilot fix-prefixed candidates appear in this inventory: 1268,
1349 and 1351. The stricter interpretation cannot use that pair without finding
another eligible fix in the interval or choosing a different pair/kind.

This screen does **not** certify a disjoint 8+20 allocation. A reasonable next
step is to qualify contract-consistent pairs and their oracle traces, then solve
the exact chronological allocation with the exclusion set and spacing rule
fixed. Raw subject counts should not be used as the freeze gate.

## Candidate planted test

`tests/test_elffile.py::test_elffile_invalid_section` is a promising Q6 target.
It constructs a truncated ELF fixture in memory and checks that the interpreter
property is `None`. The test file imports `packaging._elffile` plus standard
library modules and pytest; it does not import the higher-level task modules.
Its test body is present at the early and late inspected bases.

A local planted commit could introduce a wrong fallback for truncated program
headers in `_elffile.ELFFile.interpreter`, with a subsequent revert. That would
produce ordinary pytest assertion output without a synthetic “transient” label.
No such commit has been created or tested by this screening task.

The file has a June 2026 enum-spelling cleanup (PR 1281), and `_elffile.py` has
that cleanup and a November lazy-import change (PR 1129). Do not select those
as task references if this P is used. For the final selected task list, Q6 must
still verify every canonical base pass, unchanged result under every reference,
the actual import/dependency boundary, and whether the planted change affects
other tests. Static path separation is not a substitute for those checks.

The broader task candidate pool with source-level Q8 and churn ≥10 does not
change `_elffile.py` or `test_elffile.py`, making this a better independence
candidate than the pilot's marker-environment test.

## Remaining qualification work

Q1 execution certificates, assertion-by-assertion Q2 traces, independent Q3
solutions, pre-fix prompt retrieval for Q4, the prospectively fixed Q5 probe,
and executed Q6 checks remain outstanding. Q7 is a preference where supply
allows, rather than proof of task difficulty. Q8 needs the source-function
definition fixed before F1 is scored. These findings should narrow the pool,
not create retrospective exemptions after controller outcomes are observed.
