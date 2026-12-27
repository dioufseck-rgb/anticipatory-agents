# Depot agent: the whole job once

One agent takes over a depot, prepares, operates it for up to 104 weeks, gets
called back when its own check asks, and revises. The brief describes a business
problem and never mentions simulation or models.

| File | Role |
|---|---|
| `evidence.py` | Manager's brief, tools and the two arms. They differ only by the modeling section of the constitution. |
| `episode.py` | Takeover, weekly operation, call-backs, versions of the agent's files |
| `llm.py` | Claude and GPT clients: spending cap, journal, resume |
| `standin_depot.py` | **Stand-in world.** Replace with the native Depot-2 world. |
| `reference_agent.py` | Scripted agent for tests and conventional repair. Not an LLM. |
| `references.py` | Evaluator-only comparison policies |

Each call-back starts a fresh conversation. Only the files the agent kept carry
its understanding forward, so model reuse and repair are visible in those files.

## Offline check

The scripted agent fits a model to the packet, tunes a backlog rule inside it, and
refits after its check raises an alert. Mean 104-week cost, 12 streams (seeds 9000-9011):

| Hidden change | Repaired | Never repaired | Rule tuned on real trials | Always 48 h |
|---|---:|---:|---:|---:|
| None | $308,548 | $305,825 | $303,316 | $336,512 |
| More work | $378,903 | $401,212 | $393,418 | $378,004 |
| Lower productivity | $476,374 | $540,187 | $528,090 | $473,812 |
| New job family | $445,286 | $461,848 | $457,354 | $443,351 |

Repair pays after every change. **Always booking 48 hours does as well after a
change** and costs 9% more without one. The stand-in world therefore has little
room above generous staffing once a change has happened. These are engineering
results for a world with guessed parameters.

## Live run

Needs Linux with bubblewrap, libseccomp and `/usr/bin/python3.13`. Set
`ANTHROPIC_API_KEY` or `OPENAI_API_KEY` in the shell yourself. Never put a key in
a command, a file here or a chat.

```bash
read -rs ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY
python -m studies.depot_agent.run --live --arm constitution --condition none \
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

Not covered: the world clock does not run while the agent thinks, and the live
clients have been tested only against a local imitation of each API.
