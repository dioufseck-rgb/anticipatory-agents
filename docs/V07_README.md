# Anticipatory agents V0.7 — pathfinding

This version transfers the owned-model and persistent-plan framework to navigation. An LLM controls a discrete agent with a provisional map, a provisional model of its movement commands, an explicit self-representation, memory and a numerical route planner. It can gather evidence, revise either model and explicitly replace its route.

The recorded pilot contains **eight fresh LLM episodes on two constructed maps**, covering unchanged conditions, a closed passage, rotated movement commands and both changes together. Five controls run on every case. See [FINDINGS.md](FINDINGS.md) for the measured results and interpretation, or open **navigation-v0.7-report.html** for the self-contained report with a case selector and tick-by-tick replay. The two PNGs in `results-navigation/` provide exportable comparisons and path maps.

## What is implemented

The agent's self is the acting system: controller, map model, execution model, memory, A* planner, installed route and command adapter. Its self-model records ownership of these components and refers to the same agent and itself. The environment model is therefore one representation owned by the represented self. This is a finite reference structure; there is no consciousness measurement or self-reference ablation.

The map model is a grid of blocked/free cells. The execution model maps a nominal cardinal command to a world direction using zero through three clockwise quarter turns. Position and coordinate axes are reliable. The initial map and unrotated execution model are supplied as provisional assumptions.

The LLM manages these representations within their declared vocabulary. A deterministic A* implementation performs numerical path search from the owned map, owned rotation, observed position and goal. It never receives raw scans, raw movement evidence or physical truth. The LLM must put a correction into a model before the planner can use it.

| Action | Effect | Cost |
| --- | --- | --- |
| `advance` | Attempt 1–4 installed route commands; failed attempts still consume route items. | One tick per attempted command. |
| `scan_map` | Stay still, then observe the occupied cell and four neighbors at the return clock. | One tick and one diagnostic. |
| `probe_move` | Execute one selected cardinal command through the actual adapter; route cursor pauses. | One tick and one diagnostic. |
| `revise_models` | Explicitly patch map cells and/or change the believed rotation. | One model-revision operation; zero ticks. |
| `replan` | Compile and install a new route from current pose and owned models. | One installation; zero ticks. |

Scans never edit the map automatically. Model revisions never edit the installed command sequence. Replanning is explicit. Empty or exhausted routes remain recoverable through further observation, revision and planning. Actual goal arrival terminates immediately, including on the final allowed tick.

## Experimental design

The two hand-authored layouts have a 64-tick horizon. Hidden interventions begin at tick four and persist. The ordinary interface shows requested commands and observed displacement, without revealing the actual target of a blocked attempt. The first failed move is observationally identical in the three changed situations on each map.

Every LLM and ordinary control has four diagnostics, six route installations including the common initial plan, and eight model revisions. Ordinary controls keep fixed models, repair only the map, or jointly repair the map and execution model using deterministic evidence rules. The current-state reference has free current physical information. The hindsight reference has future physical information and uses time-expanded BFS to find earliest arrival. Those two references have explicitly different information privileges.

The design, 27 source/document/test files, case definitions and eight controller assignments were frozen before full benchmark outcomes. The pre-live suite passed **398 tests**, including 67 navigation/evaluator tests. All earlier runtime and test sources are retained unchanged except the package version. The exact V0.6 archive is preserved under `history/`; its nested history contains earlier releases.

Goal attainment is primary; arrival tick breaks successful ties. Failed attempts, diagnostics, model changes and search work are reported separately. LLM latency, tokens and generation seeds are unmeasured. The best ordinary result per case is a retrospective envelope across three controls; individual policies remain visible.

## Reproduce the saved experiment

The navigation simulation, A*, bridge, controls and evaluator use the Python standard library. The recorded environment used Python 3.12.16. Plotting requires the packages in `requirements-navigation.txt`; the complete inherited test suite also needs the dependencies in `requirements-facility.txt`.

From this directory:

```bash
python3 -m unittest discover -s tests -p 'test_navigation*.py' -v
python3 -m unittest tests.test_experiment_navigation -v
python3 -m anticipatory_agents.experiment_navigation --output results-navigation
python3 scripts/validate_navigation_release.py
python3 -m pip install -r requirements-navigation.txt
python3 scripts/plot_navigation_results.py --results results-navigation --plan experiment_plan_v07.json
node scripts/check_navigation_report.js
```

The experiment command replays the recorded LLM decisions, reruns the five controls for all eight cases and recomputes frozen-route branches. It does not request fresh LLM generations. Source hashes and registered assignment hashes must match the frozen plan. `VALIDATION.json` records release checks, and `MANIFEST.json` hashes the packaged files.

The final command uses Node to check the embedded report JavaScript against a DOM test double; it does not check browser rendering or CSS layout. Node is not needed for the navigation runtime.

To run all inherited and new tests, first install `requirements-facility.txt`, then run `python3 -m unittest discover -s tests -v`.

## Start a new controller episode

Choose a new session directory:

```bash
python3 -m anticipatory_agents.navigation_bridge start --session my-navigation-session --layout A --scenario both
```

The scenario is a runner choice and must be withheld from a controller in a new blind experiment. Give the controller only its public JSON files and the public action contract. It writes one decision tied to the current `packet_id`, then submits it:

```bash
python3 -m anticipatory_agents.navigation_bridge step --session my-navigation-session --decision my-navigation-session/responses/decision-001.json --provider my-controller
python3 -m anticipatory_agents.navigation_bridge replay --session my-navigation-session
```

An external program that receives a public request on stdin and returns one JSON decision on stdout can be driven with the bridge's `command` subcommand. The saved pilot instead uses fresh ChatGPT contexts choosing each action separately. `docs/NAVIGATION_CONTROLLER_PROTOCOL.txt` preserves the exact pilot protocol. Public/private directories enforce a procedural information boundary, not operating-system isolation.

## Where to inspect the evidence

- `anticipatory_agents/navigation_*.py`: world, maps, planner, owned-model agent, bridge and controls.
- `anticipatory_agents/experiment_navigation.py`: recorded replay, scoring and frozen-route checks.
- `live-navigation/session-*/responses/`: exact submitted controller response files.
- `live-navigation/session-*/transcript/`: original packets, raw bytes, parsed decisions, results and metadata.
- `live-navigation/session-*/private/`: evaluator state, hidden case definition and full physical receipts.
- `results-navigation/{baselines,live-pilot,summary}.json`: complete comparison and branch records.
- `docs/V07_METHOD.md`, `docs/V07_PRELIVE_AUDIT.md`, `docs/V07_POSTRUN_AUDIT.md`: design and independent reviews.
- `experiment_plan_v07.json`: prospective source hashes, cases and assignments.

These are two deterministic constructed layouts, with one LLM context per situation. They demonstrate the correction mechanisms under a bounded map/rotation vocabulary; they do not estimate general navigation reliability or isolate the value of the self-reference pointer. Frozen-route comparisons hold future commands fixed after the intervention and do not regenerate an alternative adaptive controller. For arbitrary custom cases, do not schedule closure of an occupied cell: that physical regime is outside this version's validated contract.
