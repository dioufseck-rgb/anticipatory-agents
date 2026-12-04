# Reflective agent — V0.3 findings

## What was built

A persistent agent with an explicit self-model, an environment model, a finite ownership/reference graph, a public evidence ledger, executable cost models, and an external LLM decision interface. Its self representation includes the models it holds and the controller that uses and revises them. Model changes preserve earlier versions and predictions. Conditional predictions of its own future model revisions are scored against subsequent choices; they are not enforced.

## What actually ran

- 6 illustrative live ChatGPT-mediated controller episodes; 96 accepted decisions.
- 22 deterministic baseline episodes across 11 hand-designed trials.
- Each live controller began with fresh context and was instructed to use only its public packet and its own previous public observations.
- Every submitted raw decision, request, measurement and model version is retained. The supplied scripts replay recorded decisions exactly; replay is not a second fresh LLM run.
- No standalone provider API key was configured. The optional OpenAI adapter was checked with offline mocks, not a live API call.

## Live pilot outcomes

| Trial | Survived | Useful work | Revisions | Diagnostics | Work prediction MAE |
|---|---:|---:|---:|---:|---:|
| Same world · consistent belief | yes | 11 | 0 | 0 | 0.000 |
| Same world · incorrect belief | yes | 10 | 1 | 0 | 0.300 |
| Activity-dependent interaction | yes | 7 | 1 | 1 | 0.429 |
| Changed agent efficiency | yes | 7 | 1 | 2 | 0.286 |
| Changed external workload | yes | 7 | 1 | 1 | 0.429 |
| Ambiguous cause · diagnostics unavailable | yes | 8 | 1 | 0 | 0.750 |

## Interpretation

The belief intervention holds the physical world and supplied measured memory constant while changing the initial external-demand belief. The inconsistent-belief controller ended with demand 1, made 1 model revision, and completed 10 tasks; the consistent-belief controller completed 11. This shows a particular representation correction and its action cost. It does not show a net productivity gain from correcting that belief in this world.

The live pilot produced 5 adopted model revisions, 1 executable-expression revision, and 0 explicit reflect actions. An LLM can inspect the working models and recent decisions directly in its ordinary packet; the extra reflect action mainly expands version/dependency records. Consequently, a low reflect count does not show absence of model-aware reasoning, and these trials do not establish the incremental value of a paid introspection operation.

Anticipation outcomes: condition_not_activated: 4, fulfilled: 5. A branch is activated only by its stated public measurement interval. The next action and model revision are checked separately, with a fixed deadline. Unactivated branches and termination-censored branches are not counted as successes.

Of the fulfilled branches, 3 specified a subsequent model revision and 2 predicted a next action without a model revision on that next decision. These are conditional expectations in a tiny supplied ontology, not evidence of accurate prediction of arbitrary future cognition.

The ambiguous live controller's expression revision replaced the factored cost prediction with the empirical constant `6.0`, while leaving the unresolved unit-cost and demand parameters unchanged. This is executable model building from observed aggregate behavior; it does not recover the hidden causal factors.

The activity-interaction world can expose dependence on recent work, but a controller that always charges between tasks may never encounter that dependence. Accurate predictions on the visited trajectory do not demonstrate recovery of the complete generating mechanism. Inspect its work_streak receipts before claiming structural discovery.

The ambiguous pair has identical public outcomes for every available action. Its different hidden causes cannot be uniquely identified through that interface. A useful working cost prediction can coexist with unresolved causal attribution.

A post-pilot evaluator-only probe then executed two consecutive tasks in a fresh copy of that world. On the second task, the final learned model predicted extra cost 6; the independent world produced 7. This confirms an unlearned interaction outside the visited trajectory. The probe was exploratory and its result was never supplied to the live controller.

## Scripted comparison

| Controller | Completed episodes | Survived | Useful work | Adopted revisions |
|---|---:|---:|---:|---:|
| conservative | 11 | 11 | 101 | 0 |
| diagnostic | 11 | 9 | 78 | 5 |

These baselines run the new world and are not the unchanged V2.1 controller on its old world. The conservative baseline carries forward its precautionary planning idea; the diagnostic baseline has a hand-coded calibration procedure. Both use the same bounded physical planner. Keep their full eleven-trial totals separate from the six selected live pilot trials.

## What the result does and does not establish

The implementation and tests establish finite self-reference, separation of physical truth from learned models, grounded versioned proposals, prospective logging, and functioning live model-driven decisions. The ownership graph and self/environment vocabulary were supplied by the developers. They were not discovered by the LLM. A recorded dependency statement is an inspectable claim about model use, not privileged access to the LLM's internal computation.

This small pilot does not establish general self-awareness, subjective experience, superiority over conventional controllers, reliable structural discovery, or recursive improvement of the learning algorithm. The grammar permits parameter and bounded expression changes; it does not permit inventing arbitrary new sensors, state variables, or controller code.

Model proposals are checked for syntax, finite execution, actual citations, and consistency with the cited direct measurements. They are still fallible working models. Diagnostic probes supply unusually direct measurements. Actual LLM token cost and pure inference latency were not available; the one-step cost of reflect/revise is a declared simulation convention. File/protocol isolation is not an adversarial security sandbox.

## Reproduce

```bash
python3 -m unittest discover -s tests -q
python3 -m anticipatory_agents --experiment reflective --output results-v0.3-replay
```

The second command reruns the scripted baselines and verifies every recorded live controller input/output transition. Use the external-controller bridge for a fresh LLM run; see README.md.
