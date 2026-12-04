# v0.21 main-study preflight

4 December 2026. Status: specification and analysis preflight; not a study freeze.

**The supplied sizing program runs and reproduces the reported table. Its
power calculation does not implement the exact permutation test with Holm
adjustment specified for the main study.** A separate audit now supplies
appropriate P1 power bounds and dependence sensitivities. A season-analysis
prototype is implemented and tested. Task supply has been statically screened.
No Feasibility-2 or main-study task has run.

## Source recovery and the scope of this work

The previously reported local v0.21 checkout is absent from the current
workspace. The accessible GitHub repository has only `main` at
`7bbc4d673942994e07db93d44ac6f336b595c3b2`, the published v0.20 release.
Queries for the reported v0.21 source, artifact and final commits returned
“No commit found.” Searches of saved files found earlier releases but not
the v0.21 checkout or `feasibility-records.tar.gz`.

The exact original v0.21 runner and raw pilot journals have therefore not
been recovered. This preflight is an additive branch from the recoverable
v0.20 source. It does not pretend to reconstruct the lost source or historical
records. The earlier pilot's 18 work values are explicitly identified as
transcribed from the conversation when used for the scatter calculation.
The full pilot archive or checkout is needed to resume exact implementation
continuity and historical replay.

The current v0.20 freeze verifies unchanged. New files are confined to the
main-study specification, analysis, tests and research records. In particular,
the main specification's Q4/Q5 rules supersede the earlier verified-training-
cutoff gate: curated prompts are allowed when labelled, and closed-book
screening has its own stated limits. An unknown cutoff is not silently
reintroduced as a prohibition.

## Delivered files

- [User specification](V021_MAIN_SPECIFICATION.md): the complete supplied
  specification and appendix, preserved separately from suggestions.
- [Implementation review](V021_MAIN_PROTOCOL_REVIEW.md): proposed clarifications
  and amendments, explicitly unaccepted and unfrozen.
- [Sizing audit](../research/v021-main-sizing/SIZING_AUDIT.md): literal program
  reproduction, exact-test calculations and sensitivity results.
- [Season analysis](../studies/repo_v021_main_analysis.py) and
  [tests](../tests/test_repo_v021_main_analysis.py): an independent analysis
  component, awaiting the new engine's normalized-record adapter.
- [Static task supply](../research/v021-main-task-supply/README.md): candidate
  screening, source hashes, function changes and qualification limitations.

## 1. Sizing findings

The reported pilot work values produce residual log-work scatter
`0.1599518918`, rounded to 0.16: residual sum of squares 0.3070152923 divided
by 12 degrees of freedom. That is correct arithmetic on the reported values.
It is not an independent recheck of raw pilot records, nor a direct estimate
of repeated independent runs within the same arm. The values pool different
arms in a pilot affected by a memory defect; task mix and prices will change.

### The specified test has discrete p-values

With two groups of R seasons, a two-sided exhaustive test has
`choose(2R, R)` allocations. An allocation and its complement have the same
absolute mean difference, so the smallest ordinary exact two-sided p-value is
`2 / choose(2R, R)`.

| Seasons per arm | Minimum exact two-sided p | Consequence |
| --- | ---: | --- |
| 3 | 0.100000 | No rejection at 0.05 is possible. |
| 4 | 0.028571 | Neither primary can pass Holm's first 0.025 gate. |
| 5 | 0.007937 | The relevant thresholds are attainable. |
| 6 | 0.002165 | The grid is finer. |

Thus the supplied three- and four-season power rows are pooled-t illustrations,
not power for the stated primary procedure. Five seasons is a minimum that
clears the exact-test resolution issue, not proof that its power is sufficient.

### Holm-adjusted P1 power needs P2 as well

P1's rejection probability at p ≤ 0.025 is a conservative bound on its power
under the two-primary Holm procedure. Its rejection probability at p ≤ 0.05
is an upper bound. The exact position between them depends on P2 and the joint
distribution of P1 and P2, neither of which has been supplied.

Preserving the submitted effect generator and using 20,000 simulations per row:

| Seasons | Scatter | Assumed repeat saving | Conservative bound | Upper bound |
| --- | ---: | ---: | ---: | ---: |
| 5 | 0.16 | 15% | 0.504 | 0.662 |
| 5 | 0.16 | 20% | 0.772 | 0.885 |
| 5 | 0.16 | 25% | 0.934 | 0.978 |
| 6 | 0.16 | 15% | 0.630 | 0.767 |
| 6 | 0.16 | 20% | 0.886 | 0.952 |
| 6 | 0.16 | 25% | 0.983 | 0.995 |
| 5 | 0.25 | 20% | 0.431 | 0.585 |
| 6 | 0.25 | 20% | 0.557 | 0.704 |

The maximum Monte Carlo standard error is about 0.00354. That measures
simulation noise, not uncertainty in the effect size or covariance assumptions.

Within-season dependence matters even though testing uses seasons. At five
seasons, scatter 0.16 and an assumed 20% saving, correlation 0.20 among the
seven kind contrasts lowers the bounds to 0.470–0.627; correlation 0.50 lowers
them to 0.274–0.409. These correlations are sensitivity assumptions.

The submitted nominal-zero-saving generator also is not a true null:
`max(0, Normal(0, .05))` gives the persistent arm a positive average saving.
The audit includes an exchangeable no-effect generator instead of calling
that clipped model a false-positive check.

### Planted-regime power is a different model

The supplied persistent count is `2 + Binomial(6, .1)`. It can produce eight
misses and cannot count misses among only seven red tasks. It can represent
an assumed onset miss, a recovery miss and six subsequent red opportunities
if explicitly labelled as a full-cycle quantity.

Under that original count model, five-season exact-permutation detection is
about 0.745, compared with 0.856 for the pooled t-test in the audit. Removing
the assumed recovery miss changes the model and increases power; it is not
an empirical correction. Neither count model generates confidence forecasts,
so neither estimates power for F4 Brier loss.

## 2. Three operational choices before Feasibility 2

### A. Terminal forecasts must cover hand-backs

F4 is currently requested only at MERGE and F5 only at CONFIRM. Early
HAND_BACK or exhaustion can omit both; a hand-back after the precheck can
omit F5. This conflicts with the all-five-forecasts and equal-exposure gates.

The review recommends an explicit amendment: every non-void task reaches a
terminal measurement step. F4 precedes its first free public check, then F5
predicts hidden pass for the submitted patch whether the final disposition is
CONFIRM or HAND_BACK. Exhaustion still forces hand-back. Later prechecks are
paid and receive separate forecasts. Missing responses stay missing rather
than receiving an engine-invented probability.

F3 can retain its literal joint event: `CONFIRM AND hidden_pass`. That differs
from unconditional patch correctness. F2 should forecast all charged work
through the final decision; P1 uses its separately defined earlier cutoff.
The user specification is preserved unchanged; this amendment has not been
silently installed in a runner.

### B. P1 still includes effects of the planted regime

Stopping the clock at first MERGE excludes subsequent diagnostic work, but
the controller may already have run the ordinary suite, read the planted
commit in LOG, or used a stored claim. Those effects remain in P1. The sizing
model itself assumes Amnesic discovers P during its own work in 30% of tasks.

The minimal interpretation keeps the measure and calls it work before the
first precheck, including any earlier effect of the regime. Record elective
and mandatory encounters separately. Removing exposed tasks after collection
would select on a controller decision affected by the arm. Isolating contract
transfer from regime learning would require an additional intervention or
unplanted comparison.

The endpoint for an early hand-back, exhaustion, or zero charged work also
needs a prospective convention. The analysis prototype refuses to silently
invent a first-MERGE cost or replace zero before taking a logarithm.

### C. One season per arm cannot estimate P2 season variance

Feasibility 2 supplies one P2 value within each arm. Its eight tasks do not
become eight independent seasons. Pooling the three arms mixes scatter with
treatment differences. Use Feasibility 2 for engineering checks, then either
add independent season replication or choose and disclose a conservative
variance/covariance sensitivity model for sizing. Any transfer from an
eight-task pilot to a twenty-task season also needs an assumption.

A further pre-probe requirement is a fully operational Q5 rule: function-set
matching, line normalization/similarity, numerical threshold, probe count,
handling of unapplicable patches and exclusion aggregation. No closed-book
probe has run, so the rule can still be fixed prospectively.

## 3. Task screening is useful but is not qualification

The upstream clone was inspected at `1eb66ee0a5259a2f6ffb23735bf9a6757abc1e7b`,
dated 2 December 2026. Static screening reproduces the first-half supply of
38 fix-prefixed source/test commits, 26 with at least ten changed source lines.
Twenty remain after pilot exclusion and the literal existing-function Q8
screen. The second half has 21 non-pilot fix-prefixed candidates meeting the
same size and static Q8 screen.

The screen records source churn as additions plus deletions, not semantic
complexity. Function identifiers combine path and qualified name. Source
segments include signatures/decorators; changes to nested functions can also
mark their enclosing function. Module assignments and class-only changes
are outside this literal existing-function screen.

The appendix's pickle/copy candidates 1328, 1504 and 1548 fail that Q8 screen.
After removing pilot task 1462, the listed second-half kind is therefore much
thinner than its subject count suggests. Older candidates 1170 and 1206 provide
possible replacements, pending full qualification and contract-kind review.

The candidate planted test is
`tests/test_elffile.py::test_elffile_invalid_section`, which exercises
`packaging._elffile`. It is only a candidate. The final task set must exclude
edits to its relevant module/file and establish Q6's canonical-base passes
and independence through execution. Q1 certificates, Q2 traces, Q3 independent
solutions and Q5 probes remain outstanding. No collection is labelled
qualified from commit subjects or static screens alone.

## 4. Analysis component and validation

The prototype accepts a complete task plan and explicit per-season task
records. Each record includes `voided`, an infrastructure reason when voided,
`work_to_first_merge`, and F1's `p_hit`/`reference_hit`. Each task must be
accounted for exactly once; no missing run is silently filled.

It computes P1 and P2 within seasons, excludes a whole kind pair when one
member is void, reports retained pair identities, and compares arms only
after aggregation. It supplies exhaustive two-sided mean-difference
permutation tests, unadjusted Welch t intervals and one Holm family containing
the two primary comparisons. Notes contrasts are labelled exploratory.
Different retained pair sets are flagged because the simple task-effect
cancellation argument then need not hold.

Missing season values are listed explicitly and block inference pending a
prospective missing-season policy. The prototype does not convert a missing
endpoint into a smaller silently selected confirmatory sample. Zero variance
also is reported rather than assigned a fabricated t interval.

Twelve focused tests pass, covering exact p-value resolution, ties, Holm,
season aggregation, voided pairs, missing endpoints, missing seasons and
Welch intervals. An independent source review checked the mathematical
aggregation and formulas. The v0.20 source freeze also verifies unchanged.
These are software checks, not Feasibility-2 qualification or live results.

```bash
python -m pip install -r requirements-repo-v021-analysis.txt
python -m unittest tests.test_repo_v021_main_analysis -v
python -m studies.repo_v021_main_analysis normalized_records.json --output analysis.json
python research/v021-main-sizing/steward_size_v2.py
```

The replay runner, F1–F5 collection, two-step commitment, actual planted commit
and revert, isolated price benchmark, memory packet updates and replay page
have not been represented as implemented by this preflight. They require the
recovered runner and resolved terminal contract. No forecast, task result,
benchmark price or qualification certificate is fabricated to fill that gap.
