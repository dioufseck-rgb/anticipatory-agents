# B2 Use screening — OpenAI

Python 3.9+ and its standard library are sufficient. No Docker, Anthropic key,
or extra package installation is required. The default model is
`gpt-5.4-2026-03-05`, matching B1.

Open a terminal in the folder containing `b2_use.py`. In a full repository
checkout this is `studies/workshop_b2_use`; in the standalone ZIP it is
`b2_use_openai`.

## Check without spending money

```powershell
python b2_use.py run --out runs/offline-check --cases 1 --jobs 3 --workers 1 --mock
```

Mock outputs exercise the software only. They are deliberately constructed and
are not evidence about any LLM. This mode never reads an API key or calls a provider.

## Small live check

```powershell
python b2_use.py run --out runs/openai-smoke-001 --cases 1 --arms direct_low direct_high --workers 1 --max-usd 2
```

This makes paid OpenAI calls. If `OPENAI_API_KEY` is not already set, it prompts
for the key without echoing it. Paste the key at the prompt, not into a command.
The key is held only in memory and is not saved in the output folder. A terminal
that cannot hide the input fails rather than echoing it.

The default job count is five. A case involves multiple sequential decisions,
so this is not a single API call. The $2 estimate threshold may stop the check
before all episodes finish. Increase it explicitly if needed.

## Twenty-case development pilot

```powershell
python b2_use.py run --out runs/openai-use-001 --cases 20 --max-usd 15
```

Use a new output folder when changing provider, model, script or frozen settings.
Do not reuse the earlier Anthropic run folder. Completed decisions can be reused
by repeating an identical command. The script does not persist pending background
response IDs: an interrupted request may have completed and been billed without
a saved decision. Inspect your API usage before restarting after that interruption.

The API uses background generation and polling. Requests explicitly use
`store=True` so responses can be retrieved; OpenAI stores those responses under
its API retention policy. This is distinct from the Build runner's streaming mode.
The Use runner keeps its original 16,000/64,000 low/high output caps and 25-minute
polling deadline. The separate B2 Build runner uses 32,768 tokens and 900 seconds.

## Arms and interpretation

| Arm | Assistance |
| --- | --- |
| simple rule | Supplied tuned rule, evaluated exactly without an LLM |
| direct_low | OpenAI model, low reasoning effort, state and worksheet |
| direct_high | Same OpenAI model, high reasoning effort, state and worksheet |
| model_low | Low reasoning plus exact optimal-continuation action values |
| model_nofail_low | Optional values from the same solver assuming no failures |

The default LLM arms are `direct_low direct_high model_low`. To include the
misspecified-value arm, add:

```powershell
--arms direct_low direct_high model_low model_nofail_low
```

This is a **supplied optimal-value screening experiment**. The model arm receives
a table from a dynamic-programming optimizer; it does not build, query or maintain
a PythonPDEVS model. The standalone dynamics are ordinary Python. A separate
offline comparison checked their transitions against the repository's native
PythonPDEVS reference. That agreement does not make this runner a DEVS simulator.

The report's LLM cost gap is a sum of exact action regrets along one sampled
trajectory per case. It estimates expected policy regret across samples; it is
not an exact per-case policy expectation. The simple rule's expectation is exact.
Mock successes and screening results must not be presented as Build evidence.

## Cost and records

GPT-5.4 standard pricing was checked on 24 December 2026: $2.50 per million input
tokens and $15 per million output tokens. Input is conservatively charged at the
uncached rate, even when a cache discount applies. The request selects Standard
service, and the rates and provider are frozen in `config.json`. Unsupported model
prices stop a live run rather than silently disabling the spending guard.

`--max-usd` is an estimated threshold, not a hard billing cap: in-flight calls can
overshoot it and failed/interrupted calls may have unknown usage. `--max-calls`
limits new logical decisions per invocation (default 1,000). Generation POSTs
are not automatically retried; read-only status polls can retry. Construction
cost and solver computation time are not included in the decision-latency metric.

`decisions.jsonl` holds states, visible answers, worksheets, costs and token counts;
`episodes.jsonl` holds completed episodes. Keep these live records private until
review. An invalid/incomplete answer uses the simple rule as fallback and is
counted as invalid. Reports use cases completed in every included arm; report
missing assignments separately before making any research claim.

Rebuild a report without API calls:

```powershell
python b2_use.py report --out runs/openai-use-001
```

Sources: [GPT-5.4 model and pricing](https://developers.openai.com/api/docs/models/gpt-5.4),
[background mode](https://developers.openai.com/api/docs/guides/background),
[API data controls](https://developers.openai.com/api/docs/guides/your-data).
