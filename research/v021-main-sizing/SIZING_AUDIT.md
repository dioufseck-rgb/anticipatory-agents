# v0.21 main-study sizing: reproducible preflight audit

4 December 2026.

**The supplied script reproduces its table, but its probabilities are not the
power of the exact-permutation-plus-Holm analysis specified for the main study.**
With five seasons, a 20% assumed repeat saving and scatter 0.16, the audit finds
P1 rejection probabilities between **0.772 and 0.885**, depending on the other
primary endpoint. Six seasons give **0.886 to 0.952** under the same assumptions.
These are bounds on the Holm-adjusted P1 power, not estimates of joint power or
evidence that the assumed saving exists.

This is an audit of a proposed simulation and of arithmetic on previously
reported pilot values. The original v0.21 raw task CSV and retained sessions
have not been recovered in the current workspace. No original pilot outcome
has been independently reverified here, and no new live task or closed-book
probe has run.

## Files and reproduction

- `steward_size_v2.py`: the user-supplied sizing calculation.
- `original_output.txt`: its actual output, seed 20261204 and 4,000 replicates.
- `size_audit.py`: season-level exact-permutation audit and sensitivities.
- `sizing_audit.json` and `audit_output.txt`: actual audit results, seed
  20261205 and 20,000 replicates per row.
- `pilot_scatter_check.json`: the 18 transcribed pilot values, residual
  calculation, source qualification, environment and file hashes.

Run from this directory:

```bash
python steward_size_v2.py
OPENBLAS_NUM_THREADS=1 python size_audit.py
```

The supplied script uses Python's standard library. The audit additionally
uses NumPy and SciPy; the recorded environment is Python 3.12.16, NumPy 2.3.5
and SciPy 1.17.0. The audit's maximum binomial Monte Carlo standard error is
0.00354, or 0.35 percentage points. Its approximate worst-case 95% simulation
margin is 0.69 percentage points. The original 4,000-replicate table has
maximum standard error 0.00791, or 0.79 points. These quantify simulation
noise only, not uncertainty about the effect or noise assumptions.

## 1. The supplied calculations reproduce

| Seasons per arm | Scatter | Saving 15% | Saving 20% | Saving 25% |
| --- | ---: | ---: | ---: | ---: |
| 3 | 0.16 | 0.37 | 0.58 | 0.77 |
| 4 | 0.16 | 0.53 | 0.80 | 0.94 |
| 5 | 0.16 | 0.67 | 0.90 | 0.98 |
| 6 | 0.16 | 0.77 | 0.95 | 1.00 |
| 5 | 0.25 | 0.38 | 0.61 | 0.81 |

The supplied planted calculation returns mean misses 4.9 versus 2.6, with
pooled-t detection probability 0.56 for three seasons and 0.85 for five.
Those numerical statements are correct for that program.

The program counts rejection in the expected direction using a two-sided
5% t cutoff. That is a reasonable definition of detecting an assumed saving;
it should not be mistaken for a one-sided 5% test. Under a genuine no-effect
null, rejection in that one direction is about 2.5%, while rejection in either
direction is about 5%.

### Pilot scatter arithmetic

The previously reported work reserve values are:

| Arm | Task 1 | Task 2 | Task 3 | Task 4 | Task 5 | Task 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Amnesic | 176 | 183 | 199 | 284 | 251 | 439 |
| Notes | 174 | 188 | 205 | 452 | 300 | 290 |
| Two Models | 180 | 223 | 160 | 342 | 227 | 407 |

Subtracting each task's across-arm mean log work gives residual sum of squares
0.3070152923. Dividing by 18 − 6 = 12 degrees of freedom and taking the square
root gives **0.1599518918**. Thus 0.16 is the correct rounded residual scatter
for those reported numbers.

It is not a direct estimate of independent repeated runs of the same arm.
The three values at each task come from different arms, one season per arm,
and a pilot with known memory defects. The planned prices and task mix also
change. Between-kind covariance and season-level variation cannot be estimated
reliably from this calculation. The input should remain a planning assumption
informed by reported pilot arithmetic.

## 2. Exact tests have a finite attainable p-value grid

The main specification calls for an exact permutation test over season labels.
For two groups of R independent seasons and a conventional two-sided statistic,
there are `choose(2R, R)` assignments. Every allocation has a complementary
allocation with the opposite difference and the same absolute statistic.
Consequently the smallest ordinary exact two-sided p-value is
`2 / choose(2R, R)`.

| Seasons per arm | Assignments | Smallest two-sided p | Consequence |
| --- | ---: | ---: | --- |
| 3 | 20 | 0.100000 | No two-sided 5% rejection is possible. |
| 4 | 70 | 0.028571 | Neither of the two primary tests can pass Holm's first 0.025 gate. |
| 5 | 252 | 0.007937 | Both 0.025 and 0.05 rejection thresholds are attainable. |
| 6 | 924 | 0.002165 | Both thresholds are attainable with finer resolution. |

Thus the three- and four-season t-power rows cannot describe the specified
two-sided exact primary analysis. This is a structural discrepancy, not
Monte Carlo error. Mid-p or randomized p-values would change this property,
but would be different procedures requiring explicit prospective definition.
A one-sided permutation test would also be a different choice.

The audit enumerates all assignments using absolute differences in means.
With equal group sizes, this yields the same ordering as absolute pooled-t
statistics: total sum of squares is fixed, and the pooled denominator is a
monotone function of the squared between-group contrast. Ties count as at
least as extreme, and the observed assignment is included.

## 3. Holm requires a model for the other primary endpoint

For two p-values, P1 is rejected by Holm if either:

- `p1 <= 0.025`; or
- `p2 <= 0.025` and `p1 <= 0.05`.

Therefore P1's marginal rejection probability at 0.025 is a conservative lower
bound on its Holm power, and its marginal rejection probability at 0.05 is an
upper bound. Actual adjusted power depends on P2 and the joint distribution
of the endpoints. No P2 model or variance is supplied, so reporting one exact
Holm power would invent information.

The following audit preserves the supplied clipped-saving effect generator
and independent within-season kind residuals. It changes the testing procedure
and reports both limits:

| Seasons | Scatter | Saving | Pooled t, 0.05 | Exact, 0.025: conservative Holm bound | Exact, 0.05: Holm upper bound |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 | 0.16 | 15% | 0.679 | 0.504 | 0.662 |
| 5 | 0.16 | 20% | 0.897 | 0.772 | 0.885 |
| 5 | 0.16 | 25% | 0.982 | 0.934 | 0.978 |
| 6 | 0.16 | 15% | 0.770 | 0.630 | 0.767 |
| 6 | 0.16 | 20% | 0.953 | 0.886 | 0.952 |
| 6 | 0.16 | 25% | 0.996 | 0.983 | 0.995 |
| 5 | 0.25 | 15% | 0.375 | 0.240 | 0.362 |
| 5 | 0.25 | 20% | 0.601 | 0.431 | 0.585 |
| 5 | 0.25 | 25% | 0.809 | 0.654 | 0.795 |
| 6 | 0.25 | 15% | 0.456 | 0.309 | 0.453 |
| 6 | 0.25 | 20% | 0.708 | 0.557 | 0.704 |
| 6 | 0.25 | 25% | 0.894 | 0.787 | 0.892 |

Under these particular assumptions, six seasons exceed 80% power for detecting
a 20% saving even at the conservative P1 threshold; five do not. This does not
select a final design because covariance, P2, missingness and the plausible
effect size remain unresolved.

### Within-season dependence matters

The original model averages seven independent kind contrasts. If each contrast
has residual variance `2*sigma^2` and pairwise correlation rho, the variance
of their season mean is instead:

`2*sigma^2 * (1 + 6*rho) / 7`.

A season as the unit of testing avoids counting tasks as independent
replicates, but it does not make the seven contributions to that season
independent for power planning. Persistent memory and shared controller
conditions make this a substantive uncertainty.

At five seasons, scatter 0.16 and an assumed 20% saving:

| Within-season contrast correlation | Conservative P1 Holm bound | P1 Holm upper bound |
| --- | ---: | ---: |
| 0.00 | 0.772 | 0.885 |
| 0.20 | 0.470 | 0.627 |
| 0.50 | 0.274 | 0.409 |

The 0.20 and 0.50 values are sensitivity assumptions, not pilot estimates.

## 4. The zero-saving setting is not a null

The supplied generator uses `s = max(0, Normal(repeat_saving, .05))` only in
the persistent arm. At nominal saving zero, positive draws remain while
negative draws become zero. It therefore grants persistence a positive
average saving. The audit obtains a persistent mean log contrast of −0.02043
in this setting, compared with approximately zero for Amnesic.

| Generator, five seasons and scatter 0.16 | Exact rejection in either direction at 0.05 | Rejection in saving direction at 0.05 |
| --- | ---: | ---: |
| Genuine exchangeable zero-effect null | 0.04710 | 0.02305 |
| Supplied clipped generator at nominal saving zero | 0.05860 | 0.04785 |

The second row is not a valid false-positive-rate check because its mean effect
is not zero. The first row has identical independent season distributions in
both arms; its 4.71% rejection rate is consistent with the permutation grid's
attainable 4.7619% level and simulation error.

A corrected sizing model should define a genuine zero-effect case. For example,
set the effect to exactly zero in both arms for a sharp-null check, and allow
both favorable and unfavorable season effects in sensitivity scenarios. If
heterogeneity remains only in the treated arm under a zero-mean model, the
distributions are not exchangeable: an ordinary permutation test is exact
under a sharp exchangeability/randomization null, not automatically under
every equal-means null with different variances. Specify the inferential null
and arm assignment procedure before freezing.

The original lower clipping is negligible for the positive 15–25% alternatives
shown here; the main power-table discrepancy comes from the analysis rule and
dependence assumptions. The generator also has no upper guard against a draw
at or above one, although such a draw is exceptionally remote at the supplied
parameters. A general reusable implementation should validate that domain.

## 5. The planted calculation has two different possible meanings

The supplied persistent count is `2 + Binomial(6, .1)`. It can equal eight,
so it is not a count of misses in seven red-period tasks. The second fixed
miss may intend the first task after the revert. If so, call the endpoint
full-cycle misses and state that both transition misses are assumptions.
The Amnesic model also implicitly assumes no misses in the passing periods.

Using the original count model but changing to the specified two-sided exact
test gives, at five seasons:

- Amnesic mean 4.901 misses; persistent mean 2.603.
- Pooled-t power 0.856.
- Exact permutation power **0.745** at 0.05.

This is secondary/exploratory in the protocol, so Holm adjustment for the two
primary endpoints does not apply to it. The 0.025 columns in the JSON are
generic diagnostics, not an instruction to expand the primary family.

If the intended endpoint really is seven red tasks with one assumed initial
miss, the persistent count becomes `1 + Binomial(6, .1)`. At five seasons it
has mean 1.601 misses and exact permutation power 0.960. This is a different,
more favorable assumption—not a repaired empirical result. Neither simulation
models the probabilities stated in F4, so neither gives power for F4 **Brier
loss**. A Brier-power claim needs a probability/outcome generator or suitably
replicated observed forecasts.

## 6. What Feasibility 2 can establish about size

One season per arm provides one P1 value and one P2 value per arm. It can
exercise the mechanism, discover data gaps, and supply task-level variability.
It cannot independently estimate within-arm season-to-season variance of
either primary endpoint. Treating the tasks or F1 forecasts as independent
season replicates would contradict the proposed unit of analysis.

Before confirming main-study size, either obtain independent season replication
in feasibility, or state a conservative variance/covariance model and show
sensitivity over plausible values. A rule based only on the task-residual
scatter crossing 0.20 does not address season dependence or P2 uncertainty.

The claim that task effects cancel also needs its scope retained. Fixed
additive task differences cancel from the between-arm P1 contrast when each
arm uses the same seven complete kind pairs with equal weights. They do not
cancel algebraically when different voided tasks remove different pairs in
different seasons. A missing-data rule must specify the resulting target and
analysis, and its consequences should enter the sizing sensitivity.

The main study can still use season-level inference and the proposed three
arms. The size decision should be based on its actual exact test, its two
primary endpoints, and explicit assumptions about complete seasons, rather
than treating the reproduced pooled-t table as confirmatory power.
