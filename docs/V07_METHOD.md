# V0.7: navigation with owned map and execution models

The task is to reach a known goal on one of two constructed grids. The common initial map and unrotated actuator assumption are provisional. After four physical ticks, one predeclared cell may become blocked, commands may rotate clockwise by 90 degrees, both may happen, or nothing may change. These situation labels and the intervention boundary are not controller inputs. The layouts, start and goal positions and task rules are fixed before complete benchmark runs.

## What belongs to the agent

The agent comprises the LLM controller, a map model, a model of its command adapter, memory, a numerical planner and an installed command route. Its explicit self-representation refers to this same agent and those owned components, including itself. Physical location and occupancy are outside that representation; reliable position observations connect the agent to them. This finite ownership structure implements a self-model that contains references to an environment model and to itself. Its usefulness is not assumed, and consciousness is not measured.

The LLM constructs corrections within a restricted representation language: Boolean grid-cell edits and an integer clockwise rotation from zero through three quarter turns. A* remains the numerical route solver. This version tests model management and correction, not invention of arbitrary model classes or a new path-search algorithm.

## Evidence and commitment

Every cardinal command has a requested direction, an observed starting position and an observed resulting position. An unsuccessful command discloses neither the actual attempted direction nor the blocked target. The same stationary failure can therefore be compatible with a changed map, a changed actuator or both. A local scan costs one diagnostic and one tick, then samples the occupied cell and four adjacent cells at its return clock. A probe costs one diagnostic and one tick and may move through the actuator without consuming a route item.

No observation edits a model automatically. Model revisions require explicit controller decisions and cited evidence when confidence is labeled supported. That label is a claim, not a correctness certificate. No model revision changes the already compiled route. Explicit replanning passes only the owned map, owned rotation, observed position and goal to deterministic A*, then installs a new route. Scans and movement receipts are not planner inputs.

Failed route commands consume their items. Probes and scans pause the route cursor. An exhausted route can idle, and a no-path or inconsistent-map replan installs an empty route; both states remain open to correction. Reaching the actual goal terminates immediately, even within a batch or on the final permitted tick. The planner has unit edge costs, a Manhattan heuristic, N/E/S/W neighbor order and insertion-order heap ties. The inverse believed actuator rotation compiles world-coordinate path steps into commands.

## Prospective comparison

Eight fresh LLM contexts each control one layout/situation combination. They inherit no experiment history and choose every action from the current public packet. The information restriction is a protocol, not an operating-system security sandbox. Their exact submitted response bytes, packets, decisions, results and states are retained for replay. Replaying those decisions is not fresh LLM inference.

Three ordinary controls have the same budgets: four diagnostics, six route installations including the initial one, and eight model-revision operations. They observe after each physical tick. The fixed-model control replans after discrepancies without editing its models. The map-only control scans, patches observed occupancy and replans while retaining the initial execution model. The joint adaptive control also identifies execution rotation from successful displacement, or uses scanned geometry and informative probes to resolve an ambiguous failure. Its inference is based on public evidence and owned models, not scenario labels or intervention times.

Two additional references have privileged information. The current-state reference sees true occupancy and rotation at each current tick without diagnostic time, with the same revision and plan count limits. The hindsight reference knows future physics and performs time-expanded breadth-first search with waiting available; its found route is independently replayed. It is a noncausal earliest-arrival reference for this bounded deterministic task, not an ordinary control with equal information.

The primary ordering is success first, then arrival tick. All timed-out failures tie; final geometric proximity does not stand in for reaching the goal. Report failed attempts, movement distance, idle ticks, diagnostics, revisions, plan installations and numerical search work separately. Revisions and replans cost counts but no simulated ticks. LLM wall-clock inference latency, token usage and random generation seeds are not measured.

Show individual control results. The best ordinary result per case is a retrospective envelope over the three declared controls, not one prospectively selected policy. The joint adaptive rule remains a single prospectively specified comparator across all cases.

## Model-dependent route checks

At each recorded replan whose active model identities differ from the previous installed route dependencies, fork the same current position, clock, goal and actual future physics into five branches: replan with current models, use the prior installed map with current execution, use current map with prior installed execution, use both prior identities, or retain the previous commands and cursor. Run each frozen command route until actual goal or time limit, idling after exhaustion. Do not regenerate later LLM investigations or decisions.

These are frozen-route execution checks. They establish how the selected model identities affect a route's execution from that state, conditional on suppressing subsequent adaptation. They are not full-policy counterfactuals. Dimension-specific aggregate comparisons include only checkpoints where that dimension changed; all branches remain available for inspection. The old identities are taken from the previous installed route, even if several model edits occurred before replanning.

## Limits and release checks

There are two hand-authored maps, four situations per map and one fresh controller sample per situation. The maps and actuator changes are deterministic, with reliable localization and a small model vocabulary. No statistical generalization to navigation tasks, robotics, autonomous systems or real-world environments is warranted. No ablation isolates the causal contribution of the self-reference pointer.

Freeze runtime, maps, controls, protocol, assignments, scoring and branch rules after independent pre-live review and unit tests, before any complete A/B benchmark controller outcomes. Structural reachability, deterministic search checks and short declared-map evidence prefixes are permitted during development. After operation, require exact recorded replay, unchanged frozen hashes, independent physical accounting and preservation of the prior release. Report figures cover all eight live episodes regardless of outcome. The standalone HTML report can be checked structurally and its figures inspected; actual browser rendering is a separate check and must not be claimed unless performed.
