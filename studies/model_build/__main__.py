from pathlib import Path
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
from . import domain
from .execution import image_id
from .experiment import HERE, build, evaluate, sha, summarize, write
from .provider import Provider

ROOT = HERE.parents[1]


class FixtureProvider:
    """Test fixture, deliberately omniscient. Never counted as an LLM result."""
    def ask(self, tag, messages, phase):
        packet = json.loads(messages[-1]["content"])
        q = domain.exact_values(packet["state"])
        action = min(q, key=lambda a: (q[a], a))
        return {"action": action, "worksheet": "fixture"}, {"event": "fixture", "wall_seconds": 0,
                                                                  "tokens": None, "estimated_usd": None}


def freeze(out, config, mode, image):
    files = sorted(p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    files += [ROOT / "experiments/model_build_b1.json", ROOT / "docs/MODEL_BUILD_B1.md"]
    manifest = {"mode": mode, "config": config, "image_id": image, "python": platform.python_version(),
                "pythonpdevs": importlib.metadata.version("pypdevs"),
                "openai": importlib.metadata.version("openai") if mode == "live" else None,
                "files": {str(p.relative_to(ROOT)): sha(p) for p in files},
                "git_head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                           capture_output=True, text=True).stdout.strip()}
    for path in files:
        dst = out / "frozen_source" / path.relative_to(ROOT)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(path.read_bytes())
    write(out / "freeze.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description="B1 construction-and-reuse experiment")
    parser.add_argument("mode", choices=["smoke", "live", "verify"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "experiments/model_build_b1.json")
    parser.add_argument("--image", default="situated-build-b1:local")
    parser.add_argument("--runtime", choices=["docker", "bwrap"], default="docker")
    args = parser.parse_args()
    out = args.output.resolve()
    if args.mode == "verify":
        manifest = json.loads((out / "freeze.json").read_text())
        for name, digest in manifest["files"].items():
            if sha(out / "frozen_source" / name) != digest:
                raise SystemExit("frozen dependency mismatch: " + name)
        for p in out.glob("rep-*/build/frozen_model.json"):
            record = json.loads(p.read_text())
            if record["source_file"] and sha(p.parent / record["source_file"]) != record["source_sha256"]:
                raise SystemExit("frozen candidate mismatch")
        print(json.dumps({"status": "verified", "frozen_files": len(manifest["files"])}))
        return
    config = json.loads(args.config.read_text())
    for field in ("replicates", "cases_per_build", "max_build_attempts", "max_api_calls"):
        if not isinstance(config[field], int) or config[field] < 1:
            raise SystemExit("positive integer configuration required: " + field)
    image = None
    if args.mode == "live":
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit("Configure OPENAI_API_KEY privately before a live run.")
        if args.runtime == "bwrap":
            from .isolation import identity
            from .execution import Predictor
            from .admission import assess, public_checks
            image = identity()
            if not assess(Predictor(HERE / "reference.py", image=image), public_checks())["pass"]:
                raise SystemExit("isolated runtime preflight failed")
        else:
            image = image_id(args.image)  # Fail before creating a run if isolation unavailable.
            probe = subprocess.run(["docker", "run", "--rm", "--network", "none", image,
                                    "python", "-c", "import pypdevs"], capture_output=True, timeout=30)
            if probe.returncode:
                raise SystemExit("isolated runtime preflight failed")
    else:
        config.update(replicates=1, cases_per_build=3)
    out.mkdir(parents=True, exist_ok=False)
    manifest = freeze(out, config, args.mode, image)
    rows, builds = [], []
    started = time.perf_counter()
    write(out / "status.json", {"status": "running", "mode": args.mode})
    try:
        provider = Provider(out, config) if args.mode == "live" else FixtureProvider()
        for rep in range(config["replicates"]):
            rep_out = out / f"rep-{rep}"
            rep_out.mkdir()
            if args.mode == "live":
                candidate, record = build(provider, rep_out / "build", config, image)
            else:
                candidate = HERE / "reference.py"
                record = {"accepted": True, "source_sha256": sha(candidate), "construction_seconds": 0,
                          "fixture": True, "note": "Reference fixture; no construction or LLM call occurred."}
            builds.append(record)
            rows.extend(evaluate(provider, rep_out, config, rep, candidate, record,
                                 image=image, fixture=args.mode == "smoke"))
            print(json.dumps({"replicate_completed": rep, "episodes": len(rows)}), flush=True)
        result = summarize(rows, builds)
        result.update(mode=args.mode, empirical_evidence=args.mode == "live",
                      total_elapsed_seconds=time.perf_counter()-started)
        if args.mode == "live":
            journal = [json.loads(line) for line in (out / "api.jsonl").read_text().splitlines()]
            returned = [r for r in journal if r["event"] == "returned"]
            result["api_accounting"] = {"attempts": sum(r["event"] == "started" for r in journal),
                "returned": len(returned), "provider_failures": sum(r["event"] == "provider_failure" for r in journal),
                "tokens": {k: sum(r["tokens"][k] for r in returned) for k in ("input", "output", "cached_input")},
                "estimated_usd": sum(r["estimated_usd"] for r in returned) if config["price_per_million"] else None,
                "failed_request_charges": "unknown; not imputed"}
        write(out / "summary.json", result)
        write(out / "status.json", {"status": "complete", "mode": args.mode})
        print(json.dumps({"status": "complete", "mode": args.mode, "episodes": len(rows)}))
    except BaseException as exc:
        write(out / "status.json", {"status": "incomplete", "mode": args.mode, "error_type": type(exc).__name__})
        raise


if __name__ == "__main__":
    main()
