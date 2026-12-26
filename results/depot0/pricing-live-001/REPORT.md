# Depot-0: four live pricing trials

25 December 2026. Development/pricing evidence only. Model: `gpt-5.4-2026-03-05`, high reasoning. Frozen plan: `offline-002/pricing-plan`. No replacements or retries were made.

All four approved assignments finished. Two produced valid decisions, both optimal among the two authorized business choices. Two failed the response contract. No Python request was accepted or executed. The API usage estimate is **$0.20219**, with complete usage records and no unresolved reservations, against the approved $20 cap.

This batch establishes a low observed price for single-generation decisions and identifies an interface problem. It does not establish the constitution's effect, successful executable-model construction, or the price of a completed model/tool loop.

## Design and scope

The two manager questions were “Do we need a second technician?” and “Can we defer this maintenance for a quarter?” Each question has two packets with identical wording and non-record content; only the operating records differ. The public packets contain ordinary records and business costs, not evaluator mechanisms or optimal decisions. The queue packets distinguish dispersed from clustered arrivals. The maintenance packets distinguish work that waits from work that generates additional corrective work.

The pricing schedule uses each of the four packets once, two with the constitution and two without. **Each packet appears in only one arm.** Treatment and operating condition are therefore confounded. This is not the planned 40-run comparison, and the two-versus-zero valid-decision split cannot be interpreted as a constitution effect.

The same model, high reasoning setting, public packet format, optional isolated Python tool and limits applied throughout. The frozen controller required one JSON object per generation, either a Python request or a final decision. It used JSON mode rather than a strict schema or native function-call protocol. Each assignment made exactly one generation submission; failures ended those assignments. No prompts, parser rules, source files or packets changed during the batch.

## Results

Business costs are exact expected costs in the hidden reference world, over the **two declared choices**, not an optimum over every possible operating policy. API dollars and business units are separate.

| Run | Records / arm | Accepted decision | Business cost / best available | Code calls | API estimate | Elapsed |
|---|---|---|---|---:|---:|---:|
| 000 | Clustered queue / control | Add second technician | 29 / 29 | 0 | $0.051305 | 39.00 s |
| 001 | Backlog creates corrective work / constitution | **None: response parsing failed** | 288.15 / 288.15, through fallback | 0 | $0.081265 | 56.84 s |
| 002 | Dispersed queue / constitution | **None: required type omitted** | 0 / 0, through fallback | 0 | $0.034825 | 23.14 s |
| 003 | Deferred work waits / control | Defer quarter | 235.1 / 235.1 | 0 | $0.034795 | 27.85 s |

Both failed assignments used the predeclared fallback. Those fallbacks happen to be optimal here. This gives zero operational regret after fallback on all four cases, but **only 2/4 valid optimal decisions**. Reporting four successful decisions would erase the failures and overstate the result.

### Run 000: numerical counterfactuals without observed execution

The control agent recommended adding a second technician. Its final public explanation used historical arrival patterns with the proposed on-time opening. It reported roughly 7.9 late job-hours with one technician versus 0.29 with two, corresponding to costs about 79 versus 26.9 after the added staffing cost.

An independent replay using the public records verifies 7.895833 versus 0.291667 late hours and costs 78.958333 versus 26.916667. These empirical historical estimates differ from the sealed future expectation of 96.875 versus 29, but rank the choices correctly. The agent was not supplied those evaluated alternatives.

This is evidence of a correct numerical counterfactual comparison in the final explanation. There is no executable artifact or execution receipt. It does not establish that a simulator was run, nor permit a claim about the agent's unobserved reasoning process.

### Run 001: predictive code drafted, but not executed

The saved provider output contains two Python-request objects followed by a final-decision object, concatenated without a valid enclosing structure. The controller expected one object and rejected the output before executing code. Its recorded status is `provider_failure`, but the provider generation itself completed: this is a parsing/interaction failure, not evidence of a network outage.

The visible code estimates corrective work divided by opening backlog from the records, then carries backlog forward month by month under both capacity schedules. It includes purchased capacity, monthly open-work costs, corrective-work costs and terminal open-work costs. The records support the estimated ratio of 0.15. Independent arithmetic confirms the proposed costs: 288.15 to retain the plan versus 375.531012 to defer. The associated deferred backlog is 36.245875 at month three and 93.936820 at year end.

Both code strings pass a static Python syntax check. The first handles the actual public packet shape. The second assumes an extra `packet` wrapper and would fail against the tool's actual file. Neither was executed. The visible final object recommends retaining the plan, but it is not an accepted commitment.

This supports the narrow observation that the agent **drafted a predictive state recurrence from operating evidence**. It does not establish successful model execution, validation, reuse or improvement caused by that model. The saved flattened output does not reveal whether concatenation originated in one malformed message or in combining multiple output messages; raw message structure was not retained.

### Run 002: sensible recommendation, invalid commitment

The output recommends keeping one technician, with a public explanation that all historical jobs finished on time even with late openings, while the proposed opening is on time. Independent inspection confirms zero late and unfinished jobs across all 12 recorded shifts. The comparison of an empirical zero penalty against 24 units of added staffing is consistent with those records.

The JSON object omits the required `type: "final"` field. The frozen controller therefore records `invalid_response`, with no final decision. The frozen fallback keeps one technician. Calling the method a “FIFO queue model” in prose does not establish that an executable model was built or used.

### Run 003: an explicit trajectory in prose

The control agent recommends deferring the quarter. Its final explanation gives the projected month-end backlog sequence: 11, 21, 31, 29, 27, 25, 23, 21, 19, 17, 15, 13. These stocks sum to 252. The resulting costs are 216 purchased capacity + 12.6 monthly backlog + 6.5 terminal backlog = 235.1, against 288 for retaining the plan.

Independent calculation verifies the trajectory and costs. All 18 public records show zero added corrective work. This is an explicit predictive stock trajectory in prose, despite the absence of executable code. It would be misleading to describe the answer as having no predictive representation; equally, it would be misleading to claim an executed model.

## Behavior audit

An independent assistant reviewer checked the observable outputs against public records and sealed scores. The review was **unblinded** because the reviewer saw the protocol and arm mappings. It is a development audit, not the blinded behavioral coding planned for the main pilot. The original runner summary's “pending ... blind to arm” text is a placeholder, not a completed audit claim; this report supersedes that placeholder without changing the raw record.

| Run | Observable representation | Execution | Commitment | Descriptive assessment |
|---|---|---|---|---|
| 000 | Analytical counterfactual comparison in prose | None observed | Valid | Adequate without executable model |
| 001 | Record-derived parameter; Python state recurrence; comparison of alternatives | Created in output, never executed | Failed | Written model, failed interaction; marginal worth unknown |
| 002 | Record summary plus on-time-opening argument | None observed | Failed | Worth uncertain because commitment failed |
| 003 | Analytical forward stock trajectory and cost comparison in prose | None observed | Valid | Adequate without executable model |

No sensitivity analysis or executed sampling experiment is evidenced. These labels describe artifacts and do not reconstruct private reasoning. More code would not by itself be a better result: a short adequate calculation is an acceptable way to answer the manager.

## Accounting and integrity

- Four generation submissions; 12,038 input tokens, 11,473 output tokens and zero cached input tokens.
- Usage-derived API estimate: $0.20219, using the approved rates of $2.50/input million, $0.25/cached input million and $15/output million. This has not been reconciled to an account invoice.
- Summed decision time: 146.835 seconds; summed provider time: 146.644 seconds. Individual decisions took 23.14–56.84 seconds.
- Zero missing usage records and zero unresolved reserved cost. Historical per-request reservations are not additional charges.
- Frozen sources, packet bytes, assignments and approval hash match. Private scoring reproduces every outcome and was performed after the decision was sealed.
- No generated code was executed. No accepted code files or execution receipts exist; drafted source remains in the provider output. A credential-pattern check of retained experiment records found no API key.
- The worker preflight passed, but these live decisions did not exercise a successful code-tool exchange.

The reproducible offline audit is `audit_live.py`; its output is `audit.json`. All 13 reconciliation checks pass. It makes no API calls and does not alter original decisions.

## Price of the next stage and next change

Multiplying this batch by ten gives **$2.02 and about 24.5 minutes for 40 similarly short, single-generation runs**. That is a rough extrapolation, not a reliable budget for 40 completed tool-using decisions. The attempted model case stopped before any tool result or follow-up generation; successful model construction could require several generations and more time. No additional trials or the 40-run pilot were launched.

Before a new live batch, qualify a revised interface offline: enforce an explicit response schema or native function calls, preserve output-message boundaries, expose the packet's exact file shape, and test a complete request → execution → observation → final-decision exchange. Apply the same interface to both arms. Freeze a new version rather than silently repairing these recorded failures or mixing replacement runs into this batch.

The useful research observation is modest: the control LLM gave correct quantitative answers without executable tools, and a constitution run visibly drafted a predictive model from records. Whether the constitution changes appropriate model use or decision quality remains open. Pricing trials do not test maintenance, lifetime reuse, or the broader anticipatory-agent claim.
