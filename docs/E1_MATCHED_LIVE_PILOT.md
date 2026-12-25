# E1 matched live development pilot

25 December 2026. Operational continuation of the completed high-effort calibration.

The completed high-effort direct baseline is retained without rerunning it. Three
low-effort arms use its exact three initial states, world streams and planning
seeds. These are previously observed calibration cases, not fresh confirmatory
cases. All arms have clean public state, legal actions, the supplied rule
specification and a factual worksheet.

| Arm | Assistance |
|---|---|
| D | Direct LLM selection |
| F | Fixed native PythonPDEVS experiments, then LLM selection |
| A | LLM chooses model experiments, receives results, then selects |

The model is supplied and correct. Its rollouts follow `fixed_rule_v1`; they do
not compute optimal-continuation values or predict the LLM's actual later choices.
A chooses actions, conditions, horizon, replications and outputs within the
existing ED1 schema, three design rounds and 512-transition allowance per decision.

The model is `gpt-5.4-2026-03-05`, low reasoning, default service tier. Selector
output allowance is 32,768 tokens, matching the historical high baseline. Designer
allowance remains 2,048. The physical clock pauses during API calls in every arm.
This tests computational assistance and experiment design, not running-clock
anticipation, building, repair or lifetime benefit.

The nine new assignments are case-major, D/F/A within case. A shared incremental
ceiling of $6.6424875 preserves the original $10 combined ceiling after the
baseline's $3.3575125. Maximum generation submissions: 240. Conservative maximum
request reservations can halt collection before all assignments finish. Keep
unstarted, paused, failed and completed assignments distinct. Unknown POST
outcomes block further submissions; known response IDs are retrieved without
regenerating. Resumption reuses the same manifest and journal.

The pre-request machine-readable manifest is `pilot_protocol.json` in the run
archive. It records cases/seeds by baseline identity, all configurations,
budget and source hashes. The dry run is a scripted integration check and is
excluded from LLM evidence.

Report completion and valid-decision counts, realized loss on shared outcome
streams, post-hoc exact action regret at visited states, API dollars, tokens,
provider wait time and episode elapsed time. Sum of visited-state action regrets
is pathwise; it is not an exact expected full-policy regret. Compare D/F/A within
case and show the historical high baseline separately. Three cases do not support
a general efficacy claim or a precise break-even estimate. Do not pool decisions
as independent cases or subtract realized loss from an expected optimum.

Raw live API journals remain local under the existing publication boundary.
Only source, aggregate results and audit conclusions may be published without
further authorization.

## Completed execution

All nine new assignments completed with 148 calls and no failures. Additional
usage-priced cost was $4.717875; combined with the high baseline, $8.0753875.
The independent audit passed. See the [completed comparison](../results/e1-matched-calibration/LIVE_COMPARISON_SUMMARY.md)
for decision quality, time, cost and experiment-design findings.
