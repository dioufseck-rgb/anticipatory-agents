# V0.8: terrain, movement and anticipated contact

## Question and scope

Can an LLM maintain separate estimates of terrain and its own movement, use those
estimates to prepare a contact, and correct a mistaken preparation from physical
feedback? This version extends the earlier navigation task with heights and a
synthetic landing phase. It does not simulate a person, consciousness, a fall,
toe clearance, balance, joint dynamics or biological injury.

The human stair analogy motivates a mechanism to test, rather than supplying
numerical parameters. All numerical constants below are deliberately declared
simulation choices. Millimetres and milliseconds make the equation readable;
they do not turn its tolerances into human safety thresholds.

## Environment and agent boundary

One hand-authored height field has a direct route with eight cardinal moves and
a gentler route with twelve. Each horizontal move spans 250 mm. The physical
world owns terrain height. A physical actuator has a vertical execution offset.
The agent owns an estimated height field, an estimated actuator offset, an LLM
controller, a Dijkstra planner, a persistent command sequence, a fixed immediate
contact controller, observations and memory. Its finite self representation
includes references to its own world model, body model and self representation.

Occupancy and XY localization are reliable. The task does not conflate uncertain
localization with uncertain height. It also does not give the numerical planner
raw observations or privileged physical truth.

## Contact and action-time equations

For believed relative height `d_hat` and believed vertical bias `b_hat`, the
commanded vertical target is `u = d_hat - b_hat`. With true relative height `d`
and true actuator bias `b`, the linear landing phase has

    contact_time = 300 + (u + b - d) / 0.2   milliseconds.

The committed expected contact time is 300 ms. Positive residual means later
contact and negative residual means earlier contact. No toe-catch conclusion is
inferred from earlier supporting contact.

The commanded stride duration is `base + round(0.5 * u**2)` ms. The base is
400 ms for the fast gait and 700 ms for the cautious gait. Python ties-to-even
rounding is part of the rule. This is an explicit action-time cost: a grade and
the compensation needed to traverse it affect the selected route. It is not an
energy law. Two parameterizations that issue the same `u` and gait have the same
duration and physical effect. Model accuracy and task cost are reported
separately because tolerating a small contact offset can still be cheaper than
perfect prediction.

The fast support window is +/-20 ms and the cautious window is +/-120 ms; both
use the same 0.2 mm/ms descent speed. A mismatch outside the chosen support
window adds a 600 ms recoverable coordination pause. The fixed immediate
controller handles this pause before the next LLM decision. It is an abstraction
of immediate feedback, not an LLM reasoning in milliseconds.

A contact outside the modeled stroke produces a stationary failed attempt, no
observed contact timestamp, and the 600 ms pause. A blocked target produces a
stationary attempt. A failed attempt is paid and consumes a route item. A cached
route that no longer starts at the observed position idles until replanned.

## Evidence, identifiability and correction

An ordinary receipt shows the command, XY start and finish, expected and actual
contact time, outcome and duration. It does not show true height delta or bias.
A contact residual identifies `d - b`, not its two components. A noiseless local
height scan, or a noiseless proprioceptive calibration, can supply the independent
measurement needed to separate the two on the traversed edge. Each diagnostic
costs 250 ms and one count. Two diagnostic actions are not inherently necessary.
Measurements have timestamps and attempt indices. Combining a later measurement
with an earlier contact requires the relevant component to have remained stable
between them. A probe of current actuator bias need not identify its past value
across a change boundary. Terrain is static in this declared pilot.

An environmental error and an execution error can cancel. In the combined case,
entry into a depressed column adds errors; exit from it can cancel them if both
old estimates are retained. A single correct contact is therefore insufficient
to validate both models. Replays examine the full remaining route.

Diagnostics do not edit a model. Model edits do not change an installed command
sequence. Explicit replanning compiles the revised estimates into new actions.
Every commanded contact has an expectation committed before the physics call.
Optional LLM-written predictions of the next residual are separately retained
and scored; they are not substituted for the command-level prediction.

## Prospective pilot

Four cases are declared before outcomes: clean, terrain error, body error, and
both. There is one fresh LLM controller context per case. The terrain cases lower
all free cells in column x=4 by 8 mm. The body cases add an 8 mm vertical offset
starting with attempted stride index 4 (the fifth stride). These hidden details
are not supplied to the controllers. No source or protocol is changed after
outcomes to improve the pilot. This is one constructed world, not four independent
samples from real terrain or a statistical superiority study.

Each controller receives the same initial models and route, a 20,000 ms deadline,
four diagnostics, six plan installations including the initial plan, and eight
model revisions. Initial model predictions are provisional. Accepted physical
actions are atomic; an action that finishes after the deadline is charged in full
and does not produce an on-time success. LLM computation time is not simulated
time. Token use, pure inference latency and generation seeds are not measured.

The ordinary comparisons use those same budgets:

- Fixed fast: keep the initial models and fast route.
- Fixed cautious: choose a cautious route before moving and keep the models.
- Residual adaptive: after a nonzero contact residual, take one local height
  scan, infer the actuator offset using that scan and the public contact equation,
  revise the relevant owned models, and explicitly replan fast.

A current-truth reference can inspect current full terrain and actuator state.
It is privileged and is not a proven performance bound. Fixed cautious versus
fixed fast can change both gait and route; that comparison does not isolate the
support window. Synthetic tests isolate the window with the same route and
vertical command, and verify that extra tolerance does not improve the mean
prediction.

Matched replays start immediately before factual model-dependent replanning.
They compile once with current models, prior terrain, prior body, both prior
models, or retain the old installed commands. They then execute without further
adaptation. They measure the effect on those remaining commands, not a rerun of
the whole adaptive LLM policy. The factual gait is held fixed in the newly
compiled branches. A retained older route may have a different gait and is
labeled as such.

## Falsifiable expectations and interpretation

- A correct terrain/body combination should prepare nominal contact in the
  declared deterministic equation.
- Correcting an owned model without replanning should leave the already compiled
  behavior unchanged.
- A local independent diagnostic should permit the two error sources to be
  distinguished on an observed edge.
- Height-aware route costs should affect route choice compared with minimizing
  the number of grid moves.
- An equally informed ordinary adaptive controller may match or exceed the LLM.

Success shows a working model-maintenance loop in this constructed task. It does
not establish consciousness, an advantage from explicit self-reference, human
biomechanical validity, or a learned policy that transfers between worlds.

## Scientific motivation

- Wolpert, Ghahramani and Jordan (1995), *An Internal Model for Sensorimotor
  Integration*, Science 269:1880–1882. DOI 10.1126/science.7569931.
  https://mlg.eng.cam.ac.uk/zoubin/papers/WolGhaJor95.pdf
- Duncan and McDonagh (2000), *Stretch reflex distinguished from pre-programmed
  muscle activations following landing impacts in man*, J Physiol 526:457–468.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC2270005/
- Van Dieën et al. (2007), *Balance control in stepping down expected and
  unexpected level changes*, J Biomech 40:3641–3649.
  https://doi.org/10.1016/j.jbiomech.2007.06.009
- Francksen et al. (2020), *Negotiating stairs with an inconsistent riser:
  Implications for stepping safety*, Applied Ergonomics 87:103131.
  https://researchonline.ljmu.ac.uk/id/eprint/13279/

These studies motivate anticipation and contact feedback. None validates the
synthetic cost, offset, support-window or recovery constants used here.
