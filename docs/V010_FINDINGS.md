# V0.10 findings — a fourth domain with thermal memory

## What was built

Thermal control is now a fourth configuration on the same anticipatory-agent
runtime. The five shared components (`kernel.py`, `runtime.py`, `bridge.py`,
`serialization.py`, `__main__.py`) are byte-identical to V0.9. The only changed
pre-existing Python modules are the version marker and domain registration;
five thermal modules supply the new process, model payloads, agent operations,
planner and comparisons. Sixty earlier package modules remain unchanged.

The process adds a retained heating contribution. Its current value matters to
what the next action will do, even when room temperature is known. The owned
execution model therefore contains both a response coefficient and an estimate
of internal state, with an explicit anchor time. That estimate is propagated
through public commands; it is not silently refreshed from physical truth.
The agent organization refers to both model versions, plans and dependencies,
memory, operations and remaining budgets. This is a finite representation of
its organization, without a claim of conscious awareness.

All cases and policies were frozen before four fresh LLM contexts operated the
public bridge. The LLM selected evidence, inferred and adopted coefficients,
anchored retained heat, and chose when to install plans. The equations, permitted
model family and numerical planner were supplied in advance. It did not invent
new model code or redesign the common runtime during these episodes.

Evidence: `experiments/thermal_freeze.json`, `validation/v010-original-core.json`,
`validation/v010-live-contexts.json`, and the four `live-thermal/` transcripts.

## Completed comparison

Each episode comprises 24 ten-minute intervals. The primary score is total
required-band violation in degree-minutes, over occupied AND unoccupied outcomes;
electricity cost is the secondary score. Lower is better. One degree outside the
band for ten minutes contributes ten degree-minutes. These are declared toy
bands and prices, not calibrated comfort or energy-system measurements.

| Condition | Thermostat | Fixed predictive | Adaptive predictive | Fresh LLM | Privileged reference |
|---|---:|---:|---:|---:|---:|
| Unchanged | 78.449 | 0.000 | 0.000 | 0.000 | 0.000 |
| More heat loss | 97.098 | 14.971 | 0.000 | 0.000 | 0.000 |
| Weaker heater | 78.449 | 6.267 | 0.000 | 0.000 | 0.000 |
| Both changes | 180.122 | 81.908 | 2.009 | 2.009 | 0.000 |

The reference receives current true coefficients and heat for free, bypassing
detection and diagnostic delay. Its six-step numerical planner is not a proven
global optimum. It does not know future coefficient changes.

The adaptive ordinary rule uses public information, a prespecified 0.02-degree
one-step residual trigger, one full-power measured interval when needed, explicit
coefficient/heat-state adoption, and explicit replanning. It receives the same
ordinary count budgets as the LLM. No hidden condition/time enters that rule.

| Condition | LLM cost | Adaptive cost | LLM kWh | Diagnostics: LLM / adaptive | Plans: LLM / adaptive |
|---|---:|---:|---:|---:|---:|
| Unchanged | 0.703333 | 0.715000 | 4.166667 | 4 / 0 | 9 / 24 |
| More heat loss | 1.000000 | 1.011667 | 5.333333 | 4 / 1 | 7 / 23 |
| Weaker heater | 0.866667 | 0.866667 | 4.833333 | 3 / 1 | 10 / 23 |
| Both changes | 1.296667 | 1.296667 | 6.500000 | 2 / 1 | 8 / 23 |

The heater and both-change LLM episodes execute exactly the same 24 power
commands as the adaptive rule, yielding the same physical trajectories and
scores. They use fewer installed plans and more diagnostic counts. Inference
cost and wall-clock latency were not instrumented; this is not evidence of
lower overall computation cost.

The loss episode shifts half power from interval 19 to interval 17 while using
the same total energy as the adaptive rule. The tariff difference explains its
0.011667 cost reduction. The clean LLM also improves cost by 0.011667 relative
to the per-interval predictive comparators, with zero violation.

**Context that prevents a broad performance claim:** the unchanged generic
periodic controller used in the four-profile architecture smoke achieves zero
clean-case violation at cost **0.685**, with 4.0 kWh, six plan installations and
no diagnostics. That is cheaper than the clean LLM's 0.703333. This single clean
smoke run is disclosed separately; it is not retrospectively added to the frozen
16-run primary comparator matrix. Replanning every interval with a finite
horizon is not necessarily best even with correct coefficients.

Evidence: `results-v0.10/thermal/summary.json`,
`results-v0.10/configuration-demo/summary.json`, and
`docs/THERMAL_POSTRUN_AUDIT.md`. There is only one LLM episode per condition.

## What the controllers actually did

### Heater change: correct the execution model

The physical heater gain falls from 1.4 to 1.05 at the hidden change boundary.
A zero-power interval does not reveal gain through new input, so the observed
mismatch becomes actionable when later heating differs from prediction. The
LLM obtains a full-power measured interval, infers gain 1.05 while retaining
loss 0.05, anchors measured heat at clock 11, and then explicitly replans.
It finishes with zero band violation. The environment model remains `world-000`.

### Heat-loss change: correct the environment model

A zero-power return at interval 8 is 0.324477 degrees colder than predicted,
while weather matches the forecast. At interval 9, a full-power diagnostic both
supports temperature and identifies loss 0.075, gain still 1.4 and current heat
0.7806640625. The LLM adopts those values at clock 10 and separately replans.
All subsequent current-model forecasts match their returned temperatures.

Its new execution version records confirmation rather than numerical repair:
the prior execution model already propagates to the same heat value with gain
1.4. The evaluator's branch retaining that execution model gives exactly the
same local outcome and zero fixed-command forecast error. A new version number
alone does not demonstrate improved correspondence.

### Both changes: correct knowledge and physical recovery are different

The LLM detects the unexpected cooling, pays for a full-power measurement,
infers loss 0.075 and gain 1.05, anchors heat, and replans at clock 10. Every
subsequent current-model forecast matches the returned physical temperature.
Nevertheless, the episode has two occupied-band shortfalls:

- The diagnostic interval returns 18.860115 degrees, contributing 1.398848
  degree-minutes.
- Interval 13 returns 18.938999 degrees, contributing another 0.610013
  degree-minutes after model correction.

The latter undershoot is predicted correctly while the heater is already at
full power. Model repair cannot instantly undo the physical state established
by earlier heat loss and weaker actuation. Forecast correctness and successful
control are therefore separate outcomes in this domain.

### Clean case: a diagnostic is also a control action

No model discrepancy or revision occurs. At clock 15 the LLM deliberately uses
`test_heater` to replace prepared half power with full power, supplying extra
heat at a lower tariff. It compares a nine-step continuation using the public
model, then explicitly replans to replace the stale prepared trajectory.
The proposed sequence `[1,1,1,0,0,0,0,0.5,0.5]` is also the sequence executed.
Independent public-model arithmetic confirms zero violation, a maximum of
20.899973 degrees, and remaining cost 0.263333.

This is a coherent anticipatory intervention through the permitted action
interface. It is not evidence that clean-case fault diagnosis or model repair
was necessary. The experiment cannot attribute its benefit solely to information.

Every diagnostic consumes a real interval, one diagnostic count and the physical
energy/temperature consequences of its command. An `inspect_heater` action
follows the scheduled command; there is no extra sensor fee or extra delay over
executing that same interval without measurement. Its incremental expense in
that comparison is the diagnostic count. A `test_heater` action can instead
change power and therefore change the physical trajectory.

## Local model correspondence and control consequences

Three model-change checkpoints were inspected. At each, evaluator branches
start from the same physical state and clock, then execute at most six prepared
intervals without subsequent adaptation. Every model combination separately
predicts the **same command sequence from the frozen accepted-plan branch**.
That sequence can differ from the continuing LLM's later commands. In the
output, `actual_replan` means the accepted plan kept fixed for this local test;
it does not mean a replay of all later factual decisions.

At the both-change checkpoint (clock 10), the next six intervals give:

| Models used for a fresh plan | Local violation, degree-minutes | Same-command temperature forecast MAE |
|---|---:|---:|
| Both accepted corrected models | 0.610013 | 0.000000 °C |
| Prior environment; corrected execution | 29.718201 | 0.995346 °C |
| Corrected environment; prior execution | 26.354633 | 0.958524 °C |
| Both prior models | 53.857631 | 1.992002 °C |

This separates model correspondence under identical actions from the consequences
of selecting different actions using different models. The corrected branch
still has a nonzero, correctly predicted shortfall, consistent with the physical
recovery limit above. In heater-only and loss-only cases, retaining an already
correct component leaves the corresponding branch unchanged.

Execution-model substitutions change gain and its heat-state anchor together;
they do not isolate the causal value of gain versus state correction. The
separate retained-plan branches may expire into zero power: three intervals
in the heater checkpoint, two in each other checkpoint. Their worse outcomes
must not be treated as pure model-quality effects or whole-episode policy
comparisons. These are bounded local checks, not an independent replication
of alternative adaptive controllers.

Evidence: `results-v0.10/thermal/live/*/local-checks.json` and
`docs/THERMAL_POSTRUN_AUDIT.md`. The postrun audit clarifies the frozen design's
ambiguous 'factual command sequence' wording without altering frozen code or
prelive records.

## Forecast types and evidence coverage

The runtime's numerical forecast from the accepted models is distinct from the
LLM's optional stated next-temperature forecast. The prepared plan can also
carry an older forecast from when it was installed.

Across the four LLM episodes:

- Current-model prospective forecasts: **96 of 96 physical intervals**.
- Applicable prepared-plan forecasts: **92 of 96 intervals**. A forced diagnostic
  with different power does not borrow the prepared expectation.
- Optional controller forecasts: **78 of 96 intervals**, specifically 20 clean,
  19 loss, 19 heater and 20 both-change.

All are committed before the relevant physical transition. Comparison of their
MAE values must retain this coverage distinction. A complete-state replay and
independent arithmetic audit verify the saved predictions and returns; they do
not independently establish the empirical correctness of the toy physics.

## Verification and delivery

The prospective freeze covers **140 files**. Source/protocol identities match
after all live episodes. The complete prelive suite passed **530 tests**, with
zero failures, errors or skips. Forty-three tests are new for the thermal world,
planner, agent, controls, bridge integration and arithmetic checker.

All four live sessions replay exactly: **124 accepted decisions, zero rejected**.
The independent checker matches **17,461 comparisons across 480 physical
intervals** in the twenty comparison episodes. It imports neither the physical
world nor the planner. All eighteen historical sessions—six energy, eight
navigation, four contact—still match across **4,650 exact comparisons**, retaining
376 accepted decisions and one originally recorded rejection.

The common ordinary controller also completes all four clean configurations.
The offline interactive report embeds the verified data and both figures. Its
four conditions and all 25 cursor positions were executed in a lightweight DOM
validation harness (100 states); the PNG figures were visually inspected.

## Scope of the result

The architecture extends cleanly to a domain with continuous-valued dynamics,
accumulation, latent state and future schedule requirements. The LLM successfully
operates the evidence/adoption/planning loop in these four recorded episodes.
The local tests make the practical effect of component-model correctness
inspectable rather than inferring it from rationales alone.

These results do not establish LLM superiority, learned cross-domain transfer,
autonomous invention of model families, conscious selfhood, or Rosen-style
closure. Noisy sensors, uncertain weather, arbitrary disturbances, real-building
calibration and inference cost are outside this first thermal pilot. A useful
next thermal test would separate a wrong heat-state estimate from a wrong gain,
then make diagnosis uncertain; that extension is not included in V0.10.
