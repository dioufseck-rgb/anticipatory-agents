# E1 high-effort baseline: completed live calibration

25 December 2026. Three five-job workshop cases, executed serially with
`gpt-5.4-2026-03-05`, high reasoning, default service tier. The $10 pilot completed
all three episodes through 31 valid generation requests. No failed or truncated
responses, dropped assignments, or unresolved usage reservations occurred.

| Episode | Calls | API cost (USD) | Wall minutes | Optimal / chosen actions | Summed pathwise action regret |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 12 | 1.562235 | 21.60 | 11/12 | 0.6781 |
| 2 | 9 | 0.7356225 | 10.46 | 9/9 | 0 |
| 3 | 10 | 1.059655 | 14.72 | 10/10 | 0 |
| Total | 31 | 3.3575125 | 46.78 | 30/31 | 0.6781 |

Mean episode cost was **$1.11917**, with **15.59 minutes** mean wall time.
Median request wall time was 72.35 seconds, with a range of 23.47 to 351.83
seconds. API waiting/polling consumed 2,803.16 seconds; total episode wall time
was 2,807.02 seconds. These are elapsed measurements, not pure inference time.

Reported usage was 49,591 input tokens, zero cached input tokens, and 215,569
output tokens including billed reasoning. Cost uses the frozen rates of $2.50
per million input tokens, $0.25 cached input and $15 output, checked against the
[official model page](https://developers.openai.com/api/docs/models/gpt-5.4).
It is token-usage pricing, not reconciliation against a billing invoice.

The direct controller received clean typed state, legal actions, a supplied
rule definition and a factual worksheet. It received no model experiments or
evaluated action values. The simulation clock paused during deliberation.

An independent evaluator reconstructed the recorded states and scored each
chosen nontrivial action by `Q*(state, action) - V*(state)`, using the known
0.3 first-inspection failure probability and observation-time outcome revelation.
Mean summed regret on the three observed paths was 0.226033. This is not exact
expected loss of the whole LLM policy. Thirty-one choices are clustered within
three cases, not 31 independent experimental units.

All recorded source hashes, usage arithmetic, assignment counts, state
transitions and norms passed verification. The reusable offline verification
command reproduced every verification field except its timestamp, with all
37 primary artifact fingerprints unchanged. A startup path error occurred
before any API submission and was retained separately; it is outside the live
assignment denominator.

This pilot establishes the direct baseline's cost, latency and behavior on
three calibration cases. It supplies no paired causal comparison with a
model-assisted arm and does not test anticipation, construction, repair or
lifetime break-even. The results support pricing the next comparison, not a
general quality or efficiency claim.

## Code and evidence access

- [Bounded live/dry runner](../../scripts/price_e1_high.py)
- [Offline archive verifier](../../scripts/verify_e1_high.py)

The full local archive is `results/e1-high-calibration/live-001`, including
the manifest, provider journals, episodes, report and independent verification.
It is retained in the project workspace and is not included in this public
summary commit. Publication of the raw journals and episode records was blocked
by automatic approval review pending explicit authorization. No API key is
retained in source or result artifacts.
