# V0.7 independent pre-live audit

Audit date: 2026-12-02. Disposition: **ready for the prospective source freeze; no blocking defect found in the declared eight-case pilot.** This is an implementation and design review, not a finding that the LLM improves navigation or that self-reference has a causal benefit.

The reviewer inspected the navigation cases, physical world, planner, agent, bridge, ordinary controls, privileged references, frozen-route evaluator, controller protocol, method, design declaration and freeze script. The reviewer wrote only this audit and `tests/test_navigation_boundaries.py`; no production code was changed. No complete A/B benchmark controller episode or live LLM outcome was run or inspected. Verification used synthetic fixtures, structural checks, and declared-map evidence prefixes.

## Verification performed

The following commands passed during this review:

```text
python3 -m unittest discover -s tests -p 'test_navigation*.py' -v
63 tests passed

python3 -m unittest discover -s tests -p test_experiment_navigation.py -v
4 tests passed
```

The 67 tests include the four independent boundary checks added here. They are not 67 independent experiment samples. They test deterministic implementation properties, with full control runs restricted to separate synthetic fixtures.

The final project-wide verification record, `validation/v07-prelive-tests.json`, was also inspected: 398 tests passed with zero failures, errors or skips in 24.756 seconds. It records that no complete benchmark control outcomes were seen. That full-suite run was performed by the coordinating agent; this reviewer directly ran the 67 focused tests above.

| Area | Review result and supporting checks |
| --- | --- |
| Hidden-state isolation | Ordinary movement receipts use an explicit allowlist of clock, requested command, starting position, resulting position and movement status. Actual attempted direction and target remain private. Public files exclude case labels, intervention time, physical history and evaluator truth flags. Changing private case geometry, labels, rotation schedule and physical receipts while holding public facts fixed leaves both public packets and owned-model replans unchanged. |
| Initial ambiguity | On both declared layouts, public packets are identical across all situations through the first four common route moves. The fifth move has the same public stationary-failure evidence in closure, rotation and both cases, despite different private attempted directions or targets. This prevents the failure itself from certifying which model is wrong. |
| Model ownership | A* receives only the owned map, owned rotation, observed current position and public goal. It receives neither scans nor movement receipts nor physical truth. Model confidence is a controller claim: an existing citation is required for a supported claim, but correctness is not certified. |
| Explicit commitment | Scans do not edit map models. Model revisions do not change an installed route or cursor. A replan explicitly compiles and installs a replacement route from current pose and owned models. Tests cover successive revisions, model identity reuse and atomic rejection of an invalid combined revision. |
| Persistent-route behavior | Attempted route commands consume items even when blocked. Probes can move while preserving the installed route and cursor. Exhausted routes idle. Both disconnected maps and blocked start/goal beliefs can install empty routes while leaving correction possible. The empty-route replacement rule is explicit in the public contract and method. |
| Time and terminal boundaries | Physical moves, waits and diagnostics cost one tick. A move or probe uses starting-clock physics; a scan pays its tick and samples at the return clock, including the exact change boundary. Goal arrival stops a batch immediately, and a probe can finish on the final allowed tick without consuming a route item. Timeouts stop unfinished routes without overrun. |
| Validation and replay | Strict bridge parsing rejects duplicate JSON keys, nonfinite or overflowing numbers and invalid encoding. Decisions bind to the current packet and validate count budgets. Rejected attempts preserve substantive agent state. Replay checks raw responses, requests, decisions, results, public outputs, private state and evaluator output; replay is explicitly not fresh LLM inference. |
| Planner | Deterministic A* tie behavior and inverse rotation compilation are declared. Tests compare it with BFS on synthetic grids, cover all four rotations and malformed inputs, and retain no-path results as recoverable artifacts. |

## Controls and scoring

The three ordinary controls use public-equivalent evidence and submit changes through the same action interface. The fixed-model control replans without correcting models. The map-only control adopts scanned occupancy and retains its initial execution model. The joint adaptive control uses successful displacement or an explicitly reset rotation candidate family, local scans and informative probes. It does not read scenario names, change times, actual occupancy or actual rotation to choose ordinary actions. Synthetic tests prevent access to the privileged truth-read entry points, check budget exhaustion, and replay ordinary decisions through the common runtime.

The joint control's assumption that a subsequent scan can explain a preceding failure is disclosed: local occupancy is treated as stable between those observations. Unscanned cells remain model assumptions. A compatible current rotation is retained, and an unresolved candidate family does not authorize an arbitrary correction. This is a specified adaptive rule, not an optimal partially observed controller.

The current-state reference has free access to current physical occupancy and rotation, while keeping explicit revision and plan-count limits. The hindsight reference has future information, searches time-expanded states including waits, and independently replays its found command sequence through the physical world. These information privileges are explicit; neither reference should be presented as an ordinary equal-information competitor. The hindsight computation is separately disclosed and is not matched to the ordinary planning budget.

The primary score correctly ranks goal attainment before arrival time and ties completed failures. Failed moves, diagnostics, revisions, installations and search work are reported separately. The evaluator's comparison with the best ordinary result is a **retrospective per-case envelope across the three specified ordinary controls**, not one prospectively selected deployment policy. Report individual controls as well as that comparison.

## Frozen-route evaluation

The evaluator selects recorded replans whose active model identities differ from the installed route's dependencies. The comparison's prior model identities come from that previous installed route, not merely the preceding registry entries. Each branch starts at the same physical position, clock, goal and case. The current-model branch replans; the three model substitutions replan with the declared prior identities; the retained-route branch preserves commands and cursor. All branches stop at actual goal or horizon and idle if their routes exhaust.

Synthetic tests verify branch selection, common starting state, dimension-specific identities, retained cursor, current-model command equivalence and factual event reconstruction. No later controller actions or diagnostics are regenerated. These branches therefore assess the execution of particular frozen routes conditional on withholding subsequent adaptation. They do not measure the outcome of an alternative adaptive LLM policy. Dimension-specific aggregation is restricted to checkpoints where the corresponding model dimension changed.

## Freeze and controller separation

The method and protocol agree with the implementation on the 64-tick horizon, four diagnostics, six route installations including the initial route, eight revision operations and maximum advance batch of four. The controller protocol prohibits reading simulator source, experiment plans, private state, other sessions and evaluator material. It requires each action to be chosen from current public evidence and distinguishes protocol restrictions from an operating-system sandbox.

The freeze script refuses to overwrite an existing prospective plan, requires this audit and successful pre-live verification, rejects a verification record admitting complete benchmark control outcomes, and rejects already-started registered sessions. It records the full case declaration, source hashes, previous release hash, protocol, method, audit, tests, validation records and each generated assignment and launcher prompt. The hashed imported energy modules cover the source dependency chain used by the shared canonicalization and digest helpers. Controller session names are numeric and do not themselves state a situation.

Freeze after the final pre-live validation record is written and before starting the registered sessions. Subsequent source changes invalidate the frozen-hash check. The information restriction and fresh-context designation are procedural claims; they are not security isolation or independent verification of the underlying model version. Controller instructions and public agent identifiers must continue to avoid scenario labels. No controller was consulted by this review.

## Nonblocking scope limits

1. **Custom cases that close an occupied cell are outside the verified physical regime.** General case validation does not prove that the closing cell is unoccupied at its change boundary. A custom schedule could close a cell under the agent and cause a later physical operation to reject the position. This cannot occur in the declared A/B cases: their closing cell is at least five unit moves from the start, whereas closure starts at tick four. If arbitrary dynamic cases are added later, specify and validate occupancy-at-closure semantics.
2. **The world and model vocabulary are deliberately narrow.** Localization and the coordinate frame are reliable, the initial map is supplied, map changes are Boolean cell edits, and execution alternatives are four discrete rotations. Two constructed layouts with one LLM context per situation provide case evidence, not statistical generalization or estimates of stochastic controller reliability.
3. **Self-reference is represented but not isolated experimentally.** The finite self-model records ownership of the map, execution model, route, memory and adapter and refers to itself. No ablation identifies a benefit specifically attributable to that pointer, and nothing in this design measures consciousness.
4. **Count budgets do not measure total computation.** Revisions and replans have no simulated time cost. Numerical search work is counted, while LLM inference latency, token usage and generation seeds remain unmeasured. Recorded replay establishes deterministic execution of the saved decisions, not reproducibility of future model generations.

The reviewed implementation is suitable for the stated bounded pilot with these limits retained in reporting. Results, superiority claims and post-run validation remain to be established after the freeze and registered runs.
