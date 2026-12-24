# B2 pilot-003: streamed transport retry

The same construction task used streaming, with unchanged model, prompt, reasoning, output budget and checks. The first event arrived at 5.05 seconds; 131 events were received. The stream ended with RuntimeError at 113.55 seconds, without a final model response. No HTTP status was recorded for this failure.

The fail-fast rule stopped after one assigned request; two assignments were not attempted. No complete candidate was available for admission, hidden evaluation or source review. No modeling conclusion follows.

SDK inspection shows that get_final_response raises RuntimeError when no response.completed event has arrived. This is a possible explanation, not a confirmed diagnosis: the exact exception message and stream event types were not retained. Stream contents were intentionally not logged. No further paid calls were made.
