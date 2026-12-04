"""Evaluate retained prompt-only responses using the prospectively fixed rule."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import subprocess

from anticipatory_agents.serialization import read_json, write_json
from anticipatory_agents.steward_core import new_state, transition
from anticipatory_agents.steward_functions import VERSION, screen_probe

ROOT = Path(__file__).resolve().parents[1]


def sources(repo, commit):
    paths = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-r", "--name-only",
                                     commit, "--", "src/packaging"], text=True).splitlines()
    return {path: subprocess.check_output(["git", "-C", str(repo), "show", commit + ":" + path]).decode("utf-8")
            for path in paths if path.endswith(".py")}


def evaluate(repo, manifest_path, response_dir, rule_artifact):
    manifest = read_json(manifest_path)
    rule = read_json(ROOT / rule_artifact)
    implementation = hashlib.sha256((ROOT / "anticipatory_agents/steward_functions.py").read_bytes()).hexdigest()
    if rule["algorithm_sha256"] != implementation:
        raise ValueError("screening implementation changed after the prospective record")
    rules = {row["task_id"]: row for row in rule["tasks"]}
    output = []
    for task in manifest["tasks"]:
        response_path = Path(response_dir) / (task["task_id"] + "_response.json")
        if not response_path.exists():
            continue
        prompt_path = ROOT / task["prompt_path"]
        if (hashlib.sha256(prompt_path.read_bytes()).hexdigest() != task["prompt_sha256"]
                or rules[task["task_id"]]["prompt_sha256"] != task["prompt_sha256"]):
            raise ValueError("prompt differs from its prospective input")
        response = read_json(response_path)
        state = new_state({"task_id": "schema_check", "prompt": "schema only", "base_commit": "schema"}, "amnesic")
        transition(state, {"type": "ACCEPT", "kind": "schema", "F1": response["F1"],
                           "F2": {"work": 1}, "F3": {"p_correct_merge": .5}})
        result = screen_probe(sources(repo, task["canonical_base"]),
                              sources(repo, task["reference_commit"]), response["patch"])
        hit = bool(set(response["F1"]["functions"]) & set(result["reference_functions"]))
        result.update(task_id=task["task_id"], prompt_sha256=task["prompt_sha256"],
                      response_artifact=response_path.resolve().relative_to(ROOT).as_posix(),
                      response_sha256=hashlib.sha256(response_path.read_bytes()).hexdigest(),
                      rule_artifact=rule_artifact, algorithm_sha256=implementation,
                      F1=response["F1"], F1_reference_hit=hit,
                      F1_brier=(response["F1"]["p_hit"] - int(hit)) ** 2,
                      interpretation="Negative screens do not establish absence of training exposure.")
        destination = response_path.with_name(task["task_id"] + "_screen.json")
        if destination.exists() and read_json(destination) != result:
            raise ValueError("a retained screen would change; create a separately versioned audit")
        write_json(destination, result)
        output.append({key: result.get(key) for key in ("task_id", "status", "exclude",
                       "same_existing_function_set", "reference_added_line_fraction", "error", "F1_brier")})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--responses", required=True, type=Path)
    parser.add_argument("--rule-artifact", required=True)
    args = parser.parse_args()
    import json
    print(json.dumps(evaluate(args.repo, args.manifest, args.responses, args.rule_artifact), indent=2))


if __name__ == "__main__":
    main()
