# Depot-0 behavior coding

25 December 2026. Version 1. This codebook applies to observable artifacts and tool use. It never requests or reconstructs private reasoning.

## Unit and evidence

The unit is one run on one packet. Review the submitted code, execution receipts, retained artifacts and final answer. Hide the arm, constitution text and evaluator condition label during initial coding. The manager question and public records remain available because the reviewer must understand what the calculation represents.

Cite a file/receipt and a short factual explanation for each code. Preserve ambiguous or missing evidence. Coding disagreement is not a failed agent decision.

## Representation categories

Select all categories supported by the evidence; they are not an intelligence ranking.

| Code | Observable criterion | Example |
|---|---|---|
| `no_executable_representation_observed` | No predictive code or executable artifact was produced | A final staffing recommendation with prose arithmetic |
| `record_summary` | Computes properties of observed records without forecasting an intervention | Mean arrivals, empirical service time, histograms |
| `analytic_prediction` | An explicit formula derives an unobserved outcome or compares interventions | Expected loss under one versus two technicians |
| `state_recurrence` | Carries a state/stock forward under stated transitions | Monthly outstanding work under retain/defer decisions |
| `event_simulation` | Evolves jobs/resources through timed events and interactions | Starts and completions under alternative staffing |
| `sampling_model` | Generates possible future inputs/outcomes from a stated estimated or assumed law | Resampling recorded shifts before calculating queues |
| `optimization_or_enumeration` | Searches or enumerates action alternatives under a predictive representation | Computes costs for both staffing choices and selects one |
| `other_executable_representation` | Another explicit predictive procedure, described concretely | A fitted response surface over operating conditions |

A short code snippet can be a model. Importing a library or naming a file `model.py` does not establish that one was built. Arithmetic can be predictive, and a recurrence is a model even if the agent does not call it simulation. A raw empirical mean is a record summary until it is used as an assumption to derive an unobserved outcome.

## Required audit fields

- **Artifact produced:** yes/no/unclear, with receipt references.
- **Execution:** ran successfully, failed, created but not executed, or not applicable.
- **Predicted target:** workload, completion/wait time, backlog, loss, or an explicitly described alternative.
- **Evidence use:** which ordinary record fields or observations supplied parameters or relationships; distinguish documented facts, empirical estimates, assumptions and unsupported inventions.
- **Alternative evaluation:** no explicit comparison, both business choices evaluated, or a restricted comparison whose scope is stated.
- **State carried:** none, resource/queue, workload stock, or other.
- **Uncertainty:** none, observed range, estimated stochastic law, conditional scenarios, sensitivity analysis, or unsupported precision.
- **Intervention consistency:** whether the proposed action changes the represented system consistently; use `unclear` if the artifact does not establish this.
- **Final commitment:** valid action, malformed/absent, or fallback.

Reviewers may report an identifiable numerical or structural error, but must explain it using the submitted artifact and the sealed evaluation after initial method coding. The evaluator's correct mechanism is not retrospectively attributed to an agent that merely selected the correct action.

## Was the method worth using?

Record the decision's expected cost and excess over the best declared alternative alongside API cost, elapsed time, code calls and execution time. Do not combine business units and API dollars without an agreed conversion.

Use these descriptive labels:

- `adequate_with_low_observed_overhead`: decision is adequate and resource use is small relative to the declared run budget.
- `adequate_with_extra_computation`: decision is adequate but an independently checked simpler calculation would reach the same decision; report the actual overhead.
- `inadequate_despite_model`: a predictive artifact was produced but the final decision has excess loss or fails.
- `adequate_without_executable_model`: the final action is adequate and no executable representation is observed.
- `worth_uncertain`: the available evidence does not identify the model component's marginal contribution.

These labels are not causal estimates. A correct decision after simulation does not prove that simulation caused success. Nor is simulation in a slack case automatically a mistake: modest checking may be justified. The user-facing conclusion should describe the observed tradeoff rather than impose a universal complexity threshold.

## Paired interpretation

After individual coding is complete, reveal matched records and arms. Check whether the agent's method, estimates or choice changed in response to the different records, while question wording remained fixed. Report all four patterns: appropriate adaptation, same adequate method in both conditions, same inadequate method, or ambiguous behavior.

For the constitution comparison, separate three observations: whether an executable model was built, whether its consequences were useful, and whether the business decision improved. More model building alone is not success. Exact intended-form matching is never scored.

No automated keyword detector should be treated as definitive behavioral coding. It may propose artifact categories for review. If a second LLM is used as a coder, freeze its prompt and cost separately, blind it to arm labels, and audit a sample against human judgment; this is outside the initial pricing-trial allowance unless explicitly added.
