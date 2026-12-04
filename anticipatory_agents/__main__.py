import argparse
import json
import sys
from pathlib import Path

def main():
    # New shared lifecycle commands. Historical --experiment invocations remain
    # available, with their original meanings and versioned source requirements.
    if len(sys.argv) == 1 or sys.argv[1] in {"profiles", "start", "step", "inspect", "replay", "command", "--help", "-h"}:
        from .bridge import main as bridge_main
        return bridge_main(sys.argv[1:] if len(sys.argv) > 1 else ["--help"])
    parser = argparse.ArgumentParser(description="Run anticipatory-agent experiments and recorded live LLM replay.")
    parser.add_argument("--experiment", choices=("v1", "v2", "v2.1", "reflective", "v3", "energy", "v4", "decision", "v5"), default="decision")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    if args.experiment == "v1":
        from .experiment import run
    elif args.experiment == "v2":
        from .experiment_v2 import run
    elif args.experiment == "v2.1":
        from .experiment_v21 import run
    elif args.experiment in ("energy", "v4"):
        from .experiment_energy import run
    elif args.experiment in ("decision", "v5"):
        from .experiment_decision import run
    else:
        from .experiment_reflective import run
    defaults = {"v1": "results-v0.1-replay", "v2": "results-v0.2-replay", "v2.1": "results-v0.2.1-replay", "reflective": "results-v0.3-replay", "v3": "results-v0.3-replay", "energy": "results-v0.4-replay", "v4": "results-v0.4-replay"}
    defaults.update({"decision": "results-v0.5-replay", "v5": "results-v0.5-replay"})
    output = args.output or Path(defaults[args.experiment])
    print(json.dumps(run(output), indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
