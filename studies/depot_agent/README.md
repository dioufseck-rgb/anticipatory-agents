# Depot agent: the whole job once

One agent takes over a depot, prepares, operates it for up to 104 weeks, gets
called back when its own check asks, and revises. The brief describes a business
problem and never mentions simulation or models.

| File | Role |
|---|---|
| `evidence.py` | Manager's brief, tools and two of the arms. They differ only by the modeling section of the constitution. |
| `episode.py` | Takeover, weekly operation, call-backs, versions of the agent's files |
| `llm.py` | Claude and GPT clients: spending cap, journal, resume |
| `native_depot.py` | The rebuilt native Depot-2 world, as the agents see it |
| `direct.py` | The LLM decides every Monday, with no code tool |
| `evaluate.py` | Runs saved agent code over many futures, free |
| `informed.py` | Evaluator-only planner that is told the true law; works at any price |
| `retest_plan.py`, `save_retest.sh` | Free re-test on GitHub |
| `reference_agent.py` | Scripted agent for tests and conventional repair. Not an LLM. |
| `references.py` | Evaluator-only comparison policies |

Each call-back starts a fresh conversation. Only the files the agent kept carry
its understanding forward, so model reuse and repair are visible in those files.

## The world

The depot is the rebuilt native Depot-2 in `studies/depot2_rebuild`, imported
unchanged. `native_depot.py` only translates it: it hides evaluator state, renames
records, makes the takeover week 0 after 52 past weeks, and prices labor. Hidden
changes start 48 weeks after the takeover, as in the confirmatory study. Its seed
pools are new. `seed` fixes the past the agent studies and `future` what follows.

Conventional comparisons are the confirmed model-tuned rule and rollout planner from
`studies/depot2_confirmatory`, fitted to the same 52 weeks. Unlike the agents, they
receive the depot's structure and the `pm_exposure` statistic.

### Room for improvement

At the original prices, always choosing 48 hours and 4 starts is close to the best
plan. A rollout planner **given the true law, including the change**, saves only:

| | No change | More work | Lower productivity | Failure law | New job type |
|---|---:|---:|---:|---:|---:|
| Saving against fixed 48/4 | 4.0% | 2.8% | 2.9% | 2.1% | 2.4% |

(8 streams per condition; 128 futures, 8 weeks, preventive safeguard on.) The changed
failure law also has no effect on any plan that keeps preventive work current.

`--prices higher_labor` doubles both hourly rates ($120 and $180). The physics do not
change. In an exploratory scan (8 streams), a planner given the true law saved about
8% on average against fixed 48/4 and about 10% without a change. The conventional
controllers have the original prices built in, so they are not run at this price.
`informed.py` is that planner; it is included in every comparison.

## Offline check

```bash
python -m pip install -r requirements-depot-agent.txt
python -m studies.depot_agent.run --scripted --condition capacity --out runs/depot/s1
python -m studies.depot_agent.evaluate runs/depot/s1/result.json --out runs/depot/s1-test.json
```

`evaluate.py` runs an agent's saved code over new futures in the isolated worker,
without LLM calls. The direct agent has no saved code, so it cannot be re-tested free.

### Free re-test on GitHub

Change `experiments/depot_agent_retest.json` on the `depot-agent` branch. Each job runs
one saved version of an agent's code on new futures, with no secrets and no LLM calls.
Results are committed to `results/depot-agent/<run id>/retest-<id>/`. Summarize with
`python -m studies.depot_agent.evaluate --summarize <that folder>`. `run` may be a list of
saved runs; the same versions are then tested in each.

An agent may limit its weekly computation by the clock, so its decisions can depend on
the machine. Compare versions only when they ran on the same kind of runner.

The informed planner is a reference, not a ceiling. On a single future its two-year cost
moved by about 4% when only its own forecast seeds changed, so judge on many futures.

## Live run

Needs Linux with bubblewrap, libseccomp and `/usr/bin/python3.13`. Set
`ANTHROPIC_API_KEY` or `OPENAI_API_KEY` in the shell yourself. Never put a key in
a command, a file here or a chat.

```bash
read -rs ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY
python -m studies.depot_agent.run --live --arm constitution --condition no_change \
    --weeks 12 --cap-usd 5 --out runs/depot/live-1
```

If it stops, repeat the command with `--resume`. Paid replies are replayed from the
journal. The cap covers the whole run, with the next call reserved in advance.

### From GitHub

Add the key under Settings > Secrets and variables > Actions, named
`ANTHROPIC_API_KEY`. Then set `approved` to `true` in
`experiments/depot_agent_launch.json` on the `depot-agent` branch. That commit
starts one run. The repository is public, so logs and saved transcripts are too.
Each run's settings, result and full
transcript are committed to `results/depot-agent/<run id>/`.

### Direct agent

`--arm direct` calls the LLM every Monday with all records, the open jobs and its own
notes, and no code tool (`direct.py`). It is the baseline for how such an agent would
usually be built. If the cap is reached the run stops and reports the weeks completed.

### Simulation-knowledge experiment

Four more arms ask whether simulation research, put in front of the agent, changes what it
builds. Two factors, each present or absent:

| Arm | First section | Second section | Starting file |
|---|---|---|---|
| `neutral` | neutral text | neutral text | |
| `methodology` | how to run a simulation study | neutral text | |
| `formalism` | neutral text | specifying a model in DEVS | `devs.py` |
| `both` | how to run a simulation study | specifying a model in DEVS | `devs.py` |

The neutral texts are style rules of the same length, so all four prompts are equally long.
The briefs state general method and say nothing about this depot; a test enforces both.
`devs.py` is `devs_kernel.py`, a small Parallel DEVS kernel in standard-library Python.
The `control` and `constitution` arms are unchanged, word for word.

`--weeks 0` gives a takeover-only run: the agent studies the past year, writes its model,
code and notes, commits, and the run stops. Its code is then re-tested for free.

A batch of takeovers starts when `experiments/depot_agent_takeovers.json` changes on the
`depot-agent` branch and says approved. Every job has its own budget, and the request is
refused if the budgets add up to more than its stated total. Mode `scripted` is a free
rehearsal with no key and no LLM, and saves nothing. Live runs are committed to
`results/depot-agent/<batch id>-<arm>-p<past>/`.

Not covered: the world clock does not run while the agent thinks, and the GPT client
has been tested only against a local imitation of its API.
