"""Metered serial Responses API calls; no retries, tools, or filesystem access."""
from pathlib import Path
import json
import os
import time


class CallLimit(RuntimeError):
    pass


class ProviderInfrastructureStop(RuntimeError):
    pass


def append(path, row):
    with Path(path).open("a") as stream:
        stream.write(json.dumps(row, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


class Provider:
    def __init__(self, out, config, client=None):
        if client is None:
            from openai import OpenAI
            client = OpenAI(timeout=config["api_timeout_seconds"], max_retries=0)
        self.client = client
        self.out = Path(out)
        self.config = config
        self.count = 0

    def ask(self, tag, messages, phase):
        if self.count >= self.config["max_api_calls"]:
            raise CallLimit("predeclared API call limit reached")
        self.count += 1
        budget = self.config["builder_output_tokens"] if phase == "build" else self.config["actor_output_tokens"]
        reasoning = self.config["builder_reasoning"] if phase == "build" else self.config["actor_reasoning"]
        started = time.perf_counter()
        append(self.out / "api.jsonl", {"event": "started", "tag": tag, "phase": phase,
               "request": {"model": self.config["model"], "messages": messages,
                           "reasoning": reasoning, "max_output_tokens": budget}})
        try:
            response = self.client.responses.create(
                model=self.config["model"], input=messages, reasoning={"effort": reasoning},
                text={"format": {"type": "json_object"}}, max_output_tokens=budget, store=False)
            usage = response.usage
            tokens = None if usage is None else {"input": usage.input_tokens, "output": usage.output_tokens,
                      "cached_input": getattr(usage.input_tokens_details, "cached_tokens", 0)}
            prices = self.config.get("price_per_million")
            usd = None if prices is None or tokens is None else ((tokens["input"]-tokens["cached_input"]) * prices["input"]
                   + tokens["cached_input"] * prices["cached_input"] + tokens["output"] * prices["output"]) / 1e6
            row = {"event": "provider_failure" if response.status == "failed" else "returned", "tag": tag, "phase": phase, "status": response.status,
                   "response_id": response.id, "output_text": response.output_text, "tokens": tokens,
                   "estimated_usd": usd, "wall_seconds": time.perf_counter()-started}
            if response.status == "failed":
                row.update(error_type="ResponseFailed",status_code=None,
                           response_error_code=getattr(getattr(response,"error",None),"code",None))
            append(self.out / "api.jsonl", row)
            value = None
            if response.status == "completed":
                try:
                    value = json.loads(response.output_text)
                except (ValueError, TypeError):
                    pass
            return value, row
        except Exception as exc:
            row = {"event": "provider_failure", "tag": tag, "phase": phase,
                   "error_type": type(exc).__name__, "wall_seconds": time.perf_counter()-started,
                   "status_code": getattr(exc, "status_code", None),
                   "tokens": None, "estimated_usd": None}
            append(self.out / "api.jsonl", row)
            if row["status_code"] in (400, 401, 403, 404, 429):
                raise ProviderInfrastructureStop("Provider configuration, access, or quota blocked the run") from None
            return None, row
