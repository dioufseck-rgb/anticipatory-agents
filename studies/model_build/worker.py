"""Payload-only executable worker. Installed in the isolated runtime image.

No evaluator, reference, seed generator, credentials, or repository is in image.
Only use locally with the trusted reference fixture for engineering tests.
"""
import contextlib
import importlib.util
import io
import json
import sys
import time


def run(model_path, requests):
    from pypdevs.simulator import Simulator
    calls = [0]
    original = Simulator.simulate

    def counted(self, *args, **kwargs):
        calls[0] += 1
        return original(self, *args, **kwargs)

    Simulator.simulate = counted
    started = time.perf_counter()
    try:
        # Discard candidate diagnostics: the protocol surface is structured JSON.
        with contextlib.redirect_stdout(io.StringIO()):
            spec = importlib.util.spec_from_file_location("candidate", model_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            traces = []
            per_query_calls = []
            for req in requests:
                before = calls[0]
                traces.append(module.simulate(req))
                per_query_calls.append(calls[0] - before)
        if any(n < 1 for n in per_query_calls):
            raise ValueError("each prediction must execute PythonPDEVS Simulator.simulate")
        return {"ok": True, "traces": traces, "simulation_calls": per_query_calls,
                "worker_seconds": time.perf_counter()-started}
    except Exception as exc:
        return {"ok": False, "error_type": type(exc).__name__}
    finally:
        Simulator.simulate = original


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    print(json.dumps(run(sys.argv[1], payload["requests"]), allow_nan=False))
