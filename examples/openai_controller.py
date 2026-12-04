#!/usr/bin/env python3
"""Optional live Responses API adapter: public packet in, decision JSON out.

Uses only the standard library. Required environment: OPENAI_API_KEY and
OPENAI_MODEL. No provider call was used for the shipped ChatGPT file-bridge pilot.

API reference checked during implementation:
https://developers.openai.com/api/reference/resources/responses/methods/create
JSON mode is paired with the runtime's independent schema/provenance validator.
"""

import json
import os
import sys
import urllib.error
import urllib.request


def extract_decision(response: dict) -> str:
    if response.get("status") != "completed":
        raise ValueError("provider response was not completed")
    texts = []
    for item in response.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "refusal":
                raise ValueError("provider declined the request")
            if part.get("type") == "output_text":
                texts.append(part.get("text", ""))
    raw = "".join(texts)
    decision = json.loads(raw)
    if not isinstance(decision, dict):
        raise ValueError("provider did not return one JSON decision object")
    return raw


def generate(packet: dict) -> str:
    key = os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("OPENAI_MODEL")
    if not key or not model:
        raise ValueError("Set OPENAI_API_KEY and OPENAI_MODEL in the environment; credentials must not be put in prompts or source.")
    if packet.get("done"):
        raise ValueError("episode has finished")
    payload = {
        "model": model,
        "store": False,
        "input": [
            {"role": "system", "content": packet["instructions"]},
            {"role": "user", "content": "Return one JSON decision for this public packet:\n" + json.dumps(packet, allow_nan=False)},
        ],
        "text": {"format": {"type": "json_object"}},
        "max_output_tokens": 4096,
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload, allow_nan=False).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=55) as response:
            body = json.load(response)
    except urllib.error.HTTPError as error:
        # Do not echo credential-bearing request objects or raw provider bodies.
        raise ValueError(f"Responses API returned HTTP {error.code}") from None
    return extract_decision(body)


def main() -> None:
    try:
        packet = json.load(sys.stdin)
        sys.stdout.write(generate(packet))
        sys.stdout.write("\n")
    except (ValueError, KeyError, OSError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
