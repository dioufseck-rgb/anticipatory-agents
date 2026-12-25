# ED1: designer, selector and sequential-loop integration

24 December 2026. **Offline engineering checkpoint. Zero live LLM calls.**

The experiment-query service is now connected to a bounded experiment designer,
a common action selector, native workshop execution, a persistent provider
journal and a separate private evaluator. The OpenAI adapter is implemented,
but its actual network/model compatibility has not been tested in this stage.

## What changed

At a nontrivial decision, D receives public state, observations and a factual
worksheet. F additionally receives the fixed procedure's model experiments.
A first gets up to three designer calls to specify experiments or stop; it
then uses the same selector configuration as D and F.

The host executes accepted experiment requests against the native DEVS model.
Only accepted specifications and normalized results reach the selector. Rejected
free text and designer commentary are excluded. The host requires canonical
query IDs, removing a free-text route for advising the selector through an ID.

All selectors use the same system prompt, configured model, reasoning effort,
output cap and worksheet allowance. An invalid final action ends the episode;
the host does not quietly substitute the rule. The provided rule and its role
as model continuation are explicitly described to every arm.

After a legal commitment, the actual operation advances to its next event.
Inspection outcomes enter the public record only when observed. The next
decision receives a new snapshot. The planner's hypothetical outcome stream
and the actual world's stream are separate. Active work is preserved by the
native model; model experiments cannot change the operation.

The selector can supply up to three dated completion/readiness predictions.
Their scope ends at the next intervention. A changed future action expires
earlier predictions rather than creating a false model-failure observation.
The scripted episode fixture supplies no predictions; confirmation/expiry
behavior is tested separately with explicit fixtures.

## Offline verification

**64 relevant tests passed:** 41 ED1 tests and 23 existing workshop tests.
The new checks cover:

- Adaptive round limits, stopping, invalid experiments and shared model budgets.
- Equal selector configuration, factual memory and changing public observations.
- Exclusion of designer advice, rejected text and private evaluation data.
- Illegal final actions and failed assignments without fallback substitution.
- Prediction confirmation and expiry when an intervention changes.
- Durable response reuse, retrieval of pending IDs and uncertain-submission stops.
- Price-based reservations, cached-input accounting and missing-usage reserves.
- A failed episode retained in denominators while unrelated assignments continue.
- Paused-episode reconstruction without re-buying earlier design calls.
- SDK request construction with background/stored responses, using an injected
  fake client; raw reasoning fields are not persisted.

The request journal saves the exact public prompts before submission, then
saves known response IDs before polling. SDK retries are disabled. A transport
or 5xx submission failure pauses the run if its outcome is uncertain. A known
terminal failure ends that episode. Retrieval failures preserve the known ID.
An independently recovered response ID can be attached explicitly; there is no
automatic re-submission when an ID cannot be recovered.

## Full scripted run

Three five-job cases (generator seeds 6300000–6300002), three arms, independent
world/planning streams, known failure probability 0.3. The complete assignment
manifest and source hashes are saved beside this report.

| Integration path | Episodes completed | Nontrivial decisions | Mock selector responses | Mock designer responses | Model transitions |
|---|---:|---:|---:|---:|---:|
| D | 3/3 | 30 | 30 | 0 | 0 |
| F | 3/3 | 30 | 30 | 0 | 11,310 |
| A | 3/3 | 30 | 30 | 90 | 3,077 |

There were **180 scripted responses, zero API submissions and zero API cost**.
Mock responses do not have measured token usage; zeros in token totals mean
no reported API usage, not a measured token-efficiency result.

The scripted designer follows a fixed fixture: an unconditional short-horizon
comparison, a conditional short-horizon comparison, then stop. It does not
demonstrate LLM experiment selection. Its smaller model-work count is explained
by its shorter horizons and fewer replications, not superior intelligence.

The scripted selector deliberately follows the same supplied rule in all arms
and ignores numerical evidence. Actual paths and costs therefore match across
arms: case costs 8, 24 and 25, mean 19. This equality is an integration assertion,
not evidence that experimental assistance has no value.

Running the completed assignment again caused **zero new mock submissions**.
All 180 serialized requests were audited for private-evaluator and hidden-world
data. Selector payloads were checked against the public-field allowlist. The
largest scripted input was 27,092 UTF-8 bytes, below the 256,000-byte limit.
This fixture does not exercise every possible long-trace prompt an LLM could
request; oversized inputs fail explicitly rather than being silently truncated.

## Evaluation is separate

The post-run evaluator reconstructs the states at actual decisions and computes
optimal-continuation Q and V values privately. It reports chosen-action regret,
realized cost, assignment/completion counts and complete paired cases. Forced
actions need no regret comparison. Failed choices are recorded as unscored,
not assigned a favorable zero. Percentage measures are omitted when their
initial-optimum denominator is zero.

For the scripted rule, the summed decision regret across the three completed
cases is 18.3655 in every arm. This is a diagnostic of the supplied rule along
these sampled paths, not a result about LLM reasoning or a measurement of the
whole policy's expected excess cost.

The evaluator runs after control and cannot provide answers to the designer,
selector or simulation tool. Its results are explicitly labeled private audit
data. They must not be inserted into live prompts.

## What is and is not established

Established here: the complete control path can accept designed experiments,
execute them under native DEVS semantics, keep the selector's evidence separate
from designer commentary, commit actions sequentially, retain memory, track
predictions and handle the tested provider lifecycle states without duplicate
generation.

Not established: whether an LLM designs useful experiments, selects better
actions, saves total cost/time, builds a valid model or repairs one. The earlier
model-layer finding that fixed experiments are cheap remains relevant. Extra
designer calls must earn their cost in a live comparison.

The next step is the [one-case live calibration](../../../studies/experiment_design_ed1/CALIBRATION.md).
At this checkpoint the environment had no `OPENAI_API_KEY`, and no ED1-specific
spending ceiling had been recorded. No keys from chat were copied into files.
The previous Use-pilot authorization was not reused.

## Reproduce and inspect

```bash
python -m unittest discover -s tests/experiment_design_ed1 -v
python -m unittest discover -s tests/workshop_b2 -v
python -m studies.experiment_design_ed1.run --out runs/ed1/mock --cases 3
python -m studies.experiment_design_ed1.evaluate --run runs/ed1/mock
```

Use a fresh output directory when code/prompts/assignments change. Native
Windows commands and optional SDK installation are documented in the
[implementation README](../../../studies/experiment_design_ed1/README.md).

Saved evidence:

- `manifest.json`: complete assignments, streams, configuration and executed
  Python-source hashes. Stream seeds are host-only information.
- `summary.json`: counts, completed-case costs and provider accounting.
- `audit.json`: test counts, prompt audit, replay check and archive digest.
- `scripted_records.json.gz`: lossless JSON archive of all episode records and
  all scripted provider request/response records.
- `evaluation_PRIVATE.json`: post-run action values and regret, for analysis only.

Read the archive with `json.load(gzip.open(path, 'rt'))`. No archive in this
folder should be passed wholesale to a controller; use the public prompt
construction functions instead.
