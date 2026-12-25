# ED1 calibration 001: request-contract failure

24 December 2026. This was a live engineering calibration, not a performance
comparison. All three assigned episodes failed before committing an LLM-chosen
action. Retain them in the calibration denominator.

## What ran

- Five-job generator seed 6400000; world stream 8400100; planning stream 9500100.
- D: direct selector. F: fixed simulations followed by the same selector.
  A: an LLM experiment designer followed by the same selector.
- OpenAI `gpt-5.4-2026-03-05`, low reasoning, default service tier, background
  Responses API. Prompt version `ed1-controller-v1`.
- Four POST attempts: three selector requests rejected with HTTP 400 and no
  response ID; one designer response completed with usage.

The selector input did not contain the word “JSON.” That word was present in
the top-level instructions but the Responses JSON-mode validation checks input.
The designer's schema-bearing input did contain the marker and succeeded.
This was an integration defect; it says nothing about agent decision quality.

The successful designer requested eight paired completion-horizon replications
comparing `start:A` with `wait`, without conditioning on a failure. It requested
cost, job completion times and event traces. The service accepted the request
and used its 512-transition limit. The subsequent selector request was rejected.
Successful request construction alone is not evidence that the chosen experiment
improved a decision.

## Cost and amendment

Reported usage: 1,407 input tokens, 199 output tokens, estimated **$0.0065025**.
The three rejected calls returned no usage, so their conservative reservations
of **$0.6390575** remain charged against the calibration ceiling. Reservations
are not reported actual spend. The total budget debit is **$0.64556**.

Prompt version `ed1-controller-v2` adds `response_format: JSON object` to the
common input in every arm. A provider preflight now rejects a missing marker
locally, before POST or journaling a generation. Regression tests check both
the common input and the local rejection. No failed assignment is retried.
The corrected calibration uses fresh seed 6400001 and the remaining $9.35444
of the original $10 calibration ceiling.

The runtime also required `socksio` for its configured proxy. This dependency
was installed before any generation; a non-generating model retrieval succeeded.

## Evidence

The privately retained `visible_records.json.gz` contains the full visible request/response journals,
episode records, manifest, price quote and separate private evaluation. It
contains no credentials or hidden reasoning traces and is excluded from the
GitHub tree. Public `metrics.json` records its
SHA-256; the CSV files expose the audit counts. A private evaluator artifact is
private relative to the controller: it is not supplied to any decision prompt.

API requirement: [OpenAI function-calling/JSON-mode documentation](https://help.openai.com/en/articles/8555517-function-calling-in-the-openai-api).
