# Depot1 native function interface — offline qualification

Status: **offline-qualified request and execution loop; not live-qualified**.
No API key was read, no SDK client was constructed, and no paid call was made.
The installed Python environment has no OpenAI SDK. The native request shape
was checked against the existing local ED1 adapter and the official Responses
[function-calling guide](https://developers.openai.com/api/docs/guides/function-calling)
and [migration guide](https://developers.openai.com/api/docs/guides/migrate-to-responses).
An injected recording client exercised the same `client.responses.create`
and `retrieve` calls. These checks cannot establish live model compatibility,
latency, token use, decision quality, or difficulty.

## Public contract

`studies/depot1/interface.py` imports no hidden world or evaluator. It accepts
the exact public packet with `packet_id`, `manager_request`,
`operating_specification`, `goals`, `authority`, `current_plan`, `records`, and
`records_sha256`. A wrapper or additional top-level private fields is rejected.
The same object is supplied to the model and directly to the read-only
`/work/packet.json` file in `CodeSession`; no wrapper is present in that file.

The strict native tools are:

| Tool | Required arguments | Result |
| --- | --- | --- |
| `execute_python` | `code`: string | Bounded stdout, stderr, status, and optional file artifacts, or a public validation error |
| `submit_plan` | `plan`, `basis`: string, `foreseen_consequences`: string | Accepted canonical plan, or a public schema error |

`plan` contains exactly `quarters`, an array of exactly four objects in quarter
order 1–4. Each object contains exactly `technician_hours` and
`deferral_fraction`. Choices are derived only from public authority; the frozen
packets permit hours 36, 48, or 60 and fractions 0, 0.5, or 1. Non-finite values,
boolean numbers, missing/extra keys, duplicate JSON keys, unauthorized choices,
and incorrect array lengths are rejected. Every object schema sets
`additionalProperties: false` and requires all its declared fields.

`basis` and `foreseen_consequences` are public final explanations of at most
4,000 characters each. An empty string or “unknown” is allowed. The latter is
not evidence that a prediction preceded the decision. No preliminary plan,
scratchpad, persistent file, or model artifact is required.

## Conditions and bounds

The control and constitution arms have the same evidence, native tools, model,
reasoning effort, and limits. The only system-instruction addition in the
constitution arm is the frozen constitution. `reasoning_only` has only
`submit_plan`, forced from the first request. All arms default to the frozen
`gpt-5.4-2026-03-05` model with high effort.

| Limit | Value |
| --- | --- |
| Model generations, including retries | At most 6 |
| Output allowance per generation | 32,768 tokens |
| Total output reservation ceiling | 196,608 tokens |
| Total input reservation ceiling | 2,000,000 tokens |
| Dollar ceiling per run | $5 |
| Decision wall-time acceptance window | 900 seconds |
| Public request byte ceiling | 128 KiB, including instructions and tool schema |
| Conservative context reservation per generation | At most 272,000 input tokens |
| Python calls, including malformed arguments and code failures | At most 4 |
| Malformed final schema repair | At most 1, within the same 6-generation allowance |
| Python source | 32 KiB UTF-8 per call |
| Worker CPU / wall / memory | 3 seconds / 6 seconds / 256 MiB per call |
| Each worker output log / saved file | 32 KiB / 64 KiB |
| Persisted session files | At most 16 flat text files, 128 KiB total |

The controller rejects a result arriving after the time window. This offline
qualification does not certify live transport cancellation at the deadline.
Live transport remains disabled and requires separate qualification before use.

Malformed code arguments, code errors, timeouts, source-limit errors and unknown
tools return public errors. They may be corrected only within the original
limits. Multiple native calls in one response are handled sequentially in
their supplied order, with one explicit `function_call_output` for each call.
After an accepted final plan, later calls receive a nonexecution receipt.
After a malformed final, later calls receive a schema-retry-pending receipt.
The next generation offers only `submit_plan` and forces that function. A
second malformed final stops the run. A response with no function call uses
the same single schema-only retry, rather than creating extra formatting
retries. If the malformed final occurs on generation six, the retry is recorded
as unavailable; the budget is not extended.

Missing or duplicate call IDs receive explicit local error receipts and stop
continuation. They are not fabricated into valid remote call IDs. An incomplete
provider response is retained and none of its calls executes.

## Isolation and public records

The existing Depot0 `CodeSession` is reused unchanged. Its minimal Linux
namespace, read-only mounts, resource limits and default-deny seccomp worker
deny network, repository, evaluator, host environment, credential and process
access. Harmless denial canaries and positive computation were exercised with
the real worker. This is a functional boundary check, not a formal proof against
kernel defects. Files may persist only within the same decision.

The native adapter iterates typed output items. Separate public messages remain
separate; function calls retain their item IDs, call IDs, names and public
arguments. Reasoning items become only an ID and `content_omitted: true`.
Reasoning summaries, contents, encrypted contents and raw SDK response objects
are never saved. Continuation uses `previous_response_id` and the native public
function outputs, so local logs need not reproduce internal reasoning items.

Each `turn-NN.json` stores ordered public output items, every function result,
usage, and retry markers. `decision.json` stores the accepted plan or null,
status, attempts, code-call and schema-retry counts, elapsed time, packet and
instruction hashes, and those public records. Code files retain public tool
arguments. Behavior labels default to unclassified: using Python alone does
not establish that the agent built a model. Classification must use public code,
files, results and final explanations.

Isolation failure seals a decision artifact and raises `WorkerUnavailable`.
A spending or provider uncertainty halt seals the partial decision and raises
`DecisionHalted`; both exceptions expose `.result`, preserving the failed run
in the denominator. Provider journals independently retain submissions and
known failures. Evaluator fallback scoring occurs elsewhere and never turns a
failed interface run into an accepted agent decision.

## Accounting and deployment gate

`studies/depot1/provider.py` reuses ED1's exclusive journal writer, immutable
request hashes, pre-submission dollar reservation, usage accounting, and
uncertain-submission halt. A known response ID is retrieved without another
POST; an uncertain ID-less submission is never automatically retried.

Native reservations include instructions, tool schemas, current public input,
prior public input bytes and all previous maximum output allowances, including
possible internal reasoning retained by the provider. Missing usage keeps both
dollar and token reservations outstanding. The 272,000-token conservative
context bound prevents use of standard prices for long-context requests.
The frozen proposed rate schedule is the standard nonregional default endpoint;
regional uplifts or other pricing routes require a new reviewed schedule.
No price is hardcoded into the transport: the approved schedule must be passed
to the journal. Synthetic billing tests establish refusal behavior only.

`OpenAIBackend()` fails closed. An explicitly offline injected client is
required; `allow_live=True` always raises. There is no live CLI or automatic SDK
construction. A future approved live adapter must supply the approved plan,
frozen rates, no-automatic-retry SDK settings, and a qualified time policy before
any paid submission.

## Offline evidence

`tests/test_depot1_interface.py` contains 31 passing tests, including:

- Full native request → real worker → native result → final-plan cycle.
- Direct packet reads, persistent files, read-only packet, denied network, and
  absent host paths/environment in that real worker.
- Real code error and real wall timeout, followed by an accepted final plan.
- Multiple calls, every call ID/result, final-call stopping, strict validation,
  source and code-call limits, schema-only retries, and reasoning-only limits.
- Separate messages and removal of private-reasoning canaries from journals.
- Fake billing reservation refusal, total token limits, context pricing bound,
  missing-usage reservations, known-ID retrieval, and no uncertain-POST retry.
- Sealed failures for late, incomplete, unavailable-worker and provider-halt
  cases; packet and worker identity checks; provider dollar ceiling mismatch.

The unit test log is `results/depot1/interface-test-log.txt`. The separate
`studies/depot1/qualify_interface.py` check exercises frozen actual packets
across all arms with scripted responses and the real worker. Neither suite is
evidence about what an LLM chooses or whether the research hypothesis holds.
