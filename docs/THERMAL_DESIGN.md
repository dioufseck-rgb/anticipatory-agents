# V0.10: thermal inertia in the common anticipatory-agent runtime

## Question

Can a fourth domain run through the V0.9 kernel, runtime, organization interface,
and file bridge without editing those shared components? Within that domain, can
an LLM manage a world model and an execution model that also contains a latent
state estimate, then explicitly correct its models and replace prepared plans?

The new dynamics, temperature bands, schedules, and prices are declared synthetic
experiment choices. They are not a calibrated building, an empirical comfort
study, or a safe real-world thermostat specification. This release tests a small
modeling and control arrangement, not consciousness or closure to efficient
causation. The environment, model family, planner, and permitted revision fields
are authored in advance. The LLM chooses observations, hypotheses, adoption, and
planning time within that family; it does not synthesize new model code.

## Process and ownership

For interval t, with power u in {0, 0.5, 1}:

    q[t+1] = rho*q[t] + (1-rho)*gain*u[t]
    T[t+1] = T[t] + loss*(outdoor[t]-T[t]) + q[t+1]

The observed room temperature is T. The retained heating contribution q has units
of degrees Celsius per interval in this toy model; it is not joules or a physical
heater temperature. Known rho=0.5 provides inertia. The owned environment model
contains loss. The execution model contains gain plus a q estimate anchored at
an explicitly recorded clock. Its current q estimate is propagated using its
own gain and the public history of issued commands. It never silently reads the
plant's actual q. The organizational self-reference includes both model versions,
the installed plan and its dependencies, memory, operations, and count budgets.

The planner receives observed T, estimated q, accepted coefficients and the
public schedule. It exhaustively searches up to six intervals, with deterministic
ties, for minimum total required-band violation, then minimum electricity cost.
Its fixed-command prediction API is separate from command selection. The planner
does not import or call the private world transition. No global-optimum claim is
made for this finite horizon; no terminal value is included.

## Public task and private conditions

Each episode has 24 ten-minute intervals, initial T=17 and q=0, supplied loss=0.05
and gain=1.4. Occupancy applies to outcomes 4 through 10 and 14 through 24. Array
occupied[i] selects the band for the temperature AFTER transition i. The occupied
band is [19,21], and the unoccupied band is [16,23]. The outdoor forecast is exact
in this pilot: six intervals each at 8,7,6,7 degrees. Tariffs for those blocks are
0.12,0.30,0.18,0.25 currency units/kWh; full electrical power is 2 kW.

Four cases have identical initial public packets. At the start of interval 8
(the ninth transition), privately: clean keeps both coefficients; loss changes
loss to 0.075; heater changes gain to 1.05; both changes both. Neither the change
time nor the case name or changed values is supplied to the live controller.
Future schedule and weather inputs are public, while future parameter changes
are not. There is no observation noise or forecast error in this first pilot.

## Explicit operations and costs

Advance executes 1–4 prepared intervals. A plan is an immutable artifact indexed
by absolute interval; after it expires, the documented fallback is zero power.
Revising models does not modify its commands. Replan explicitly installs a new
plan from the accepted models and the current public temperature/state estimate.

Inspect-heater uses the currently prepared power for one interval and measures q
before and after it. Test-heater instead applies full power for its one interval
and returns the same measurements. Both consume one diagnostic, time and the
actual energy/temperature consequences. Neither automatically adopts a model or
rewrites a plan. With nonzero power and nonzero indoor/outdoor contrast, this
noiseless observation identifies gain and loss in the supplied family. Full power
therefore both probes and heats: its task benefit is not purely informational.

All ordinary controllers share 4 diagnostics, 8 revision operations and 32 plan
installations, including the common initial plan. Revisions and installations
take zero simulated time and have no money charge; LLM wall-clock/inference cost
is not included. Optional LLM next-temperature predictions are recorded before
execution and scored separately from planner predictions.

The runtime commits two forecasts before each physical transition: the current
model's forecast for the actual command, and the installed plan's earlier
prepared expectation when that command still applies. A discrepancy can thus
reflect a stale prepared state trajectory even when a current model is adequate.

## Prespecified comparisons

There is one fresh LLM context for each of four conditions. These are four pilot
episodes, not independent replication sufficient for an LLM superiority claim.
Development agents have inspected source and ordinary-control outcomes; live
controller agents start without that conversation. Their common instruction is
recorded verbatim in THERMAL_CONTROLLER_INSTRUCTIONS.txt. They can read only their
public session by protocol. This is an audited research information boundary in
a shared filesystem, not a hardened security sandbox.

Ordinary controls use the same public actions, budgets, physics and scoring:

1. Reactive thermostat: install one interval from the current required band,
   without using future occupancy to choose power. Occupied threshold is the band
   midpoint, unoccupied threshold its lower edge. It uses the same schedule index
   as the anticipatory planner. Replacing the common initial plan costs one plan.
2. Fixed-model predictive: replan each interval using unchanged supplied models.
3. Adaptive predictive: replan each interval; if the last current-model residual
   exceeds 0.02 degrees, spend a full-power measured interval, explicitly infer and
   adopt loss/gain/current-q, then replan. No hidden condition/time enters this rule.
4. Current-truth reference: a separately labeled privileged comparator. It reads
   current true parameters for free before each interval, adopts changed values
   plus true q only on a parameter change, and replans. It retains ordinary count
   limits but bypasses diagnosis and detection delay. It knows no future changes
   and is not a proven optimum.

Primary score is total degree-minutes outside required bands over all outcomes,
with electricity cost as a lexicographic secondary score. Occupied/unoccupied
violation, energy, resource counts and forecast errors are also reported. Source,
cases, evaluation protocol and ordinary policies are frozen before live episodes;
there is no parameter tuning to live outcomes. Engineering baseline checks before
the freeze are disclosed as development, not prospective LLM evidence.

## Local causal and correspondence checks

At each factual replan following a model-version change, evaluator branches start
with the exact same physical state and elapsed history. They compare the new
plan, prior environment model, prior execution model, both prior models, and the
previous installed plan. Each branch runs at most six intervals with no subsequent
adaptation. Execution-model replacement changes gain and heat-state anchor
together. Retained plans can expire into zero-power fallback, which is counted.
These are local prepared-plan effects, not estimates of complete alternative
adaptive-controller performance or the isolated value of a measurement.

Separately, every model variant predicts the exact SAME factual command sequence.
That checks fixed-action correspondence rather than conflating prediction quality
with different chosen actions. Arithmetic validation independently recomputes
physical transitions, electricity, temperature-band penalties, diagnostic
measurements and prospective one-step forecast values from recorded inputs. Live
bridge replay verifies saved requests, exact responses, state/checkpoint hashes,
results, public organization and final outcomes. Historical replay checks ensure
the earlier three domains retain their recorded behavior.
