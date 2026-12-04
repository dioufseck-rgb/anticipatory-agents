# Anticipatory agents — V2.1

Version 0.2.1 adds a connection from unresolved evidence to planning. The agent
keeps its accepted estimate separate from the cost it prepares for while a
change remains unconfirmed. The accepted estimator is unchanged from V2.

The project is an independent, deterministic research testbed for progressively
studying anticipation, an agent's model of its own action costs, and eventual
maintenance of its capabilities. The implemented mechanism is narrow and inspectable.

## Run

Python 3.10 or newer; standard library only. From this directory:

```bash
python3 -m unittest discover -s tests -v
python3 -m anticipatory_agents --experiment v2.1 --output results-v0.2.1-replay
```

This runs 492 episodes plus six matched-evidence sequences for four rules. No
API key, external service, language model, or package installation is needed.
The default output path ends in `-replay`, preserving the recorded release data.
Choose a new directory to preserve a prior replay too.

Earlier experiments remain runnable:

```bash
python3 -m anticipatory_agents --experiment v2 --output results-v0.2-replay
python3 -m anticipatory_agents --experiment v1 --output results-v0.1-replay
```

## Read the results

- [FINDINGS.md](FINDINGS.md): principal results, tradeoffs, and their interpretation.
- [Experiment report](results-v0.2.1/report.md): complete tables and measurement definitions.
- `experiment_plan_v021.json`: frozen protocol, exact controlled conditions, and hypotheses.
- `results-v0.2.1/episodes.json`: observations, prospective predictions, conditional plans,
  public receipts, updates, and separate evaluator-only outcomes.
- `results-v0.2.1/paired_diagnostics.json`: common-history checks and both hidden continuations.
- `results-v0.2.1/matched_evidence.json`: accepted predictions and planning assumptions
  under identical measured evidence.
- `VALIDATION.json` and `MANIFEST.json`: verification results and file hashes.
- `history/anticipatory-agents-v0.2.zip`: complete unchanged previous release,
  which also preserves the original V0/V1 release.

## The new distinction

After one successful action indicates extra WORK cost 5, the confirmed learner
still accepts cost 3 and stores candidate 5 with one of two required observations.
V2 plans only with its accepted cost. V2.1 also consults the candidate:

```text
planning cost = accepted cost, if there is no pending candidate
planning cost = max(accepted cost, pending candidate), otherwise
```

An increased candidate can therefore affect action immediately, while acceptance
still requires two matching observations. A lower candidate does not relax the
planning cost until accepted. This asymmetry reflects the supplied energy-survival
objective. It is a precautionary assumption among represented costs, not a
statistical confidence bound or a guarantee about future cost changes.

There is no time expiry. Charge and idle provide no WORK-cost information. A new
successful WORK observation can confirm, replace, or clear the pending candidate.
Censored failed WORK contributes no exact cost sample. A receipt agreeing with
the accepted cost clears pending evidence; two matching changed-cost observations
replace the accepted cost.

## Predictions and plans have different meanings

Every action record preserves two prospective channels:

| Field | Meaning |
| --- | --- |
| `predicted_energy_after` | The chosen action's predicted result under the accepted cost. |
| `predicted_brownout` | Brownout prediction under the accepted cost. |
| `planning_work_cost` | The precautionary cost governing V2.1's search. |
| `planning_predicted_energy_after` | The chosen action's conditional result under that planning cost. |
| `plan` and `score` | A trajectory and objective conditional on the planning cost. |
| `precaution_active` | A supported higher pending cost currently raises the planning assumption. |

The fields are captured before execution. A precautionary plan is not relabeled
as the accepted prediction. Error metrics retain this distinction; no retrospective
learning event changes what was logged as the earlier prediction.

## Controls and common assumptions

| Policy | Accepted-cost update | Cost used for planning |
| --- | --- | --- |
| `frozen_reserve` | None; stays at 3 | Accepted cost |
| `instant_reserve` | Each exact WORK sample | Accepted cost |
| `confirmed_reserve` | Two matching changed-cost samples | Accepted cost |
| `provisional_reserve` | Same two-sample rule | Higher accepted or pending cost |

All four use the same forward-search algorithm, public supply forecast, remaining
horizon, lexicographic objective, and tie order. The objective is survival, then
successful steps, then completed work, then final energy. Ties prefer WORK,
CHARGE, then IDLE.

The common reserve requires energy at least 8 before every simulated WORK action.
It is derived from known base cost 1 plus the supplied supported extra-cost upper
bound 7. It can prevent an immediate deficit within that bound, but does not
establish viability of a future plan. The world still has capacity 12, charging
rate 5, nominal extra WORK cost 3, and terminal brownout on an energy deficit.
Exactly zero at a step boundary is permitted.

## Public I/O

Before action, the policy receives an `Observation`: time, horizon, current energy,
current supply, and remaining public supply forecast. After action, it receives
only a `PublicReceipt`: time, action, energy before and after, completed-work flag,
and brownout flag.

Successful WORK reveals an effective extra cost as measured energy decrease
minus known base cost. The actual cost schedule, scenario family, disturbance
condition, and evaluator's full `StepResult` are never passed to the agent.
The same physical I/O can therefore be simulated without granting the agent
privileged access to the evaluator's world.

This is an information boundary inside one Python process, not an adversarial
security sandbox. Accurate sensors, known base/charging dynamics, supplied cost
support, and the forecast interface remain assumptions. Neither version diagnoses
why a cost changed or repairs the underlying capability.

## The experiments

**Previously seen cases:** the 48 V2 cases and 27 V1 cases are reused for four
controllers, yielding 300 natural episodes. Four physical payloads overlap the
two suites. They provide regression and mechanism coverage, not unseen validation.

**Paired controlled conditions:** 24 pairs vary decision energy (8, 9, 10, 11),
powered steps after the prefix (1, 2), and subsequent outage length (5, 7, 9).
Each pair has a persistent-cost world and a resolved-cost world. All controllers
first execute the same forced sequence: one WORK at cost 5, two CHARGE actions,
then enough IDLE actions to set the decision energy.

The two worlds deliver identical public histories before free decisions. In one,
extra cost remains 5; in the other, it returned to 3 after that first WORK. The
confirmed and provisional controllers reach the intervention with identical
accepted cost 3 and pending candidate 5 supported by one sample. Only the decision
rule linking pending evidence to planning differs.

There are 48 distinct intervention conditions, but 30 physical world payloads:
some conditions share world schedules while imposing different forced-prefix
lengths. Four controllers yield 192 intervention episodes, for 492 total episodes.
Forced actions are excluded from precaution-decision and free-work counts.

**Matched evidence:** six standardized sequences give all four rules the same
WORK receipts. Energy resets to 11 between measurements; estimator state persists.
The confirmed and provisional accepted estimates must agree exactly, isolating
the new decision connection from the unchanged acceptance rule.

All conditions and parameters were fixed before the outcomes were collected.
They are hand-designed diagnostics rather than independent random samples.

## Implementation

- `provisional.py`: new policy, conditional planning, and dual prospective records.
- `adaptive.py` and `cost_model.py`: unchanged V2 controller and estimator.
- `v21_cases.py`: frozen paired intervention specifications.
- `experiment_v21.py`: reuses the original receipt runner and adds separate
  precaution, evidence-age, accepted-prediction, and planning-assumption metrics.
- `world.py`, `policies.py`, `scenarios.py`, and earlier experiment modules:
  preserved earlier implementations.
- `tests/`: transition, estimator, planner, protocol, and integration checks.
- `ROADMAP.md`: implemented capacities and proposed next questions.

## Intellectual starting points

The broader research questions were prompted by Robert Rosen's work on anticipation
and biological organization. The particular estimator, precaution rule, reserve,
and case matrix are our own engineering simplifications.

- Rosen (1958), *The representation of biological systems from the standpoint of the
  theory of categories*: https://doi.org/10.1007/BF02477890
- Rosen (1985), *Anticipatory Systems*, original-book preview:
  https://api.pageplace.de/preview/DT0400.9781483286273_A23884472/preview-9781483286273_A23884472.pdf
- Rosen (1991), *Life Itself*: https://cup.columbia.edu/book/life-itself/9780231075657/

This release measures an operational mechanism involving an agent's model of its
own action. It does not measure subjective experience, full organizational closure,
or recursive improvement of the learning algorithm.
