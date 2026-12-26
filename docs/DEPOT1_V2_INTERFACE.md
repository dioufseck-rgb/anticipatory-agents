# Depot-1 v2 submission and confirmation interface

Development version, 25 December 2026. Offline only. Original Depot-0 and Depot-1 code, packets, decisions and results remain unchanged. The remaining twelve original probe runs are held. No new live transport or paid-run authorization is provided.

## Contract

All three arms use the same native function interface and public packet. `reasoning` is the first schema field: it requests a **brief public rationale**, not private reasoning or a chain of thought. `foreseen_consequences` follows, then `plan`. The review function also places its rationale before its plan. Ordering is verified at the SDK-shaped request boundary; it cannot guarantee what order a provider generates argument fields in.

No schema default or example answer carries the current plan. All legitimate action choices remain in the enums. The current plan remains factual operating evidence in the packet. Its values are not an instruction to retain it. This revision does not claim that anchoring caused the original inconsistencies or that schema order cures them.

`submit_plan` checks only the public action authority and required data types. It also checks the public annual overtime limit when present: total booked hours above the public regular-hours allowance cannot exceed the stated annual limit. Staff absence affects productive capacity in the world, not paid hours or this authority check. No hidden world, evaluator, business cost or optimal action is consulted.

A valid initial submission is **pending confirmation**, not an accepted final decision. The next generation receives exactly:

> You submitted this plan:
> [the mechanically serialized submitted plan]
> Confirm it or correct it once using review_plan.

The bracketed line above describes the substitution, not an answer example sent to the agent. The actual message contains only the exact submitted plan and that request. It includes no costs, scores, hints, new evidence or detected contradiction. The only available function is `review_plan`.

A `confirm` response must repeat the same plan. A `correct` response supplies one replacement. The system does not judge the rationale's quality, rewrite a contradictory plan, or ask for another substantive review. A premature review in the same response as initial submission is rejected: the plan must first be shown back in a separate generation. No Python executes after initial submission. Extra calls after an accepted review are rejected and retained.

## Retention and failures

`initial_submission`, `confirmation`, `final`, `plan_changed`, each public output item, and each function receipt are retained. Private provider reasoning is omitted, as in the original adapter. The final `plan` is populated only after valid confirmation/correction. A missing or failed review leaves the initial submission visible but no final plan; a separate evaluator must charge the public current-plan fallback and report the failure separately. No fallback is silently inserted by this interface.

There is one shared schema-only retry across malformed initial submissions and reviews. It is not an extra substantive review and supplies no new evidence or code access. A malformed retry fails the run. Code errors and timeouts return to the agent within the existing code allowance.

## Shared limits and offline checks

All arms receive a total maximum of seven generations, including confirmation and retries. The sixth generation forces initial submission if it is still missing, leaving the seventh for review. Ignoring that instruction does not extend the cap; an initial submission at the seventh generation remains unconfirmed and fails. Four Python calls, 32,768 output tokens per generation, 900 seconds and the configured $5 maximum cover the entire episode, including review. The seventh-generation allowance is a version change for every arm, not an uncharged retry. A later live protocol must price it explicitly.

The native journal must use `max_calls=7` and `max_total_output_tokens=7*32768`; the offline qualifier does so. The interface refuses a backend marked live. Native SDK-shaped offline recording clients and the existing isolated worker test request, execution, receipt, submission and review without API calls. The worker retains its no-network, no-repository, no-evaluator and no-credential restrictions.

Run the focused tests with:

```sh
python -m unittest discover -s tests -p test_depot1_v2_interface.py -v
```

`studies/depot1_v2/qualify_interface.py` exercises actual public packets across all three arms using a scripted client and real isolated worker. These are plumbing checks, never evidence of LLM behavior. Its scripted plan is a legal fixture derived from the public choice sets, not an evaluated recommendation or an example supplied in the prompt.

## Offline qualification result

The focused interface suite passed 22 tests. All four frozen v2 public packets, crossed with all three arms, also completed twelve native-shaped request/worker/submission/confirmation cycles in `results/depot1-v2/packet-interface-002/summary.json`, with zero paid calls. Each cycle retains initial and final plans and the exact neutral review message.

The first actual-packet qualification attempt exposed a test-fixture formatting issue: integer deferral `1` was correctly canonicalized to float `1.0` by the public validator, but the qualifier compared the echo text to its noncanonical fixture. The submitted plan had completed correctly. The qualifier now validates/canonicalizes its fixture before comparison; the failed assertion remains documented in `packet-interface-001/summary.json`. This was not a live result or a change to decision semantics.
