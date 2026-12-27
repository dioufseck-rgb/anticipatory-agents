"""Replay every saved self-model actual week with the independent engine."""
from __future__ import annotations
from pathlib import Path
import gzip
import hashlib
import json
import math


def assert_equal(a, b, path="root"):
    if isinstance(a, dict):
        if set(a) != set(b):
            raise AssertionError(f"{path}: keys differ")
        for key in a:
            assert_equal(a[key], b[key], f"{path}.{key}")
    elif isinstance(a, (list, tuple)):
        if len(a) != len(b):
            raise AssertionError(f"{path}: length differs")
        for i, (x, y) in enumerate(zip(a, b)):
            assert_equal(x, y, f"{path}[{i}]")
    elif isinstance(a, float):
        if not math.isclose(a, float(b), rel_tol=1e-11, abs_tol=1e-5):
            raise AssertionError(f"{path}: numerical mismatch {a} vs {b}")
    elif a != b:
        raise AssertionError(f"{path}: value differs")


def audit(out: Path) -> dict:
    from .world import default_law, initial_state
    from .independent import step, rule_action, heuristic_action
    manifest = json.loads((out / "manifest.json").read_text())
    summary = json.loads((out / "summary.json").read_text())
    source = Path(__file__).parent
    for name, digest in manifest["source_sha256"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == digest, name
        assert hashlib.sha256((out / "source_snapshot" / name).read_bytes()).hexdigest() == digest, name
    horizon = manifest["setting"]["horizon"]
    futures = manifest["setting"]["futures"]
    params = tuple(manifest["rule_params"])
    episodes = 0
    replayed = 0
    checks = 0
    failures = []
    for seed in manifest["seeds"]:
        for arm in ("wrong_plain", "correct_plain", "wrong_guarded", "correct_guarded"):
            path = out / f"{seed}-{arm}"
            metadata = json.loads((path / "summary.json").read_text())
            frames = [json.loads(line) for line in gzip.open(path / "trajectory.jsonl.gz", "rt")]
            assert len(frames) == metadata["complete_weeks"]
            mismatches = 0
            conditional = 0
            forecast_weeks = 0
            previous = initial_state()
            for week, frame in enumerate(frames):
                assert frame["week"] == week
                before = frame["state_before"]
                assert_equal(previous, before, "trajectory_continuity")
                expected, record = step(before, tuple(frame["action"]), default_law(), seed, week)
                assert_equal(expected, frame["state_after"], "independent_state")
                assert_equal(record, frame["record"], "independent_record")
                if week % horizon == 0:
                    assert frame["mode"] == "lead_planner"
                    detail = frame["decision"]
                    best = min(range(len(detail["values"])), key=lambda i: (detail["values"][i], i))
                    assert best == detail["selected_index"]
                    assert frame["action"] == detail["actions"][best]
                    assert detail["forecast_weeks"] == len(detail["actions"]) * futures * horizon
                    forecast_weeks += detail["forecast_weeks"]
                else:
                    assert frame["mode"] == "deployed_rule"
                    actual = tuple(rule_action(before, default_law(), params))
                    predicted = actual if arm.startswith("correct") else tuple(heuristic_action(before, default_law()))
                    if arm.endswith("guarded") and any(j["kind"] == "pm" and j["remaining"] > 1e-8 for j in before["jobs"]):
                        actual = actual[0], 4
                        predicted = predicted[0], 4
                    assert list(actual) == frame["action"]
                    assert list(predicted) == frame["conditional_self_prediction"]
                    mismatches += actual != predicted
                    conditional += 1
                previous = frame["state_after"]
                replayed += 1
            assert mismatches == metadata["conditional_mismatches"]
            assert conditional == metadata["conditional_checks"]
            assert forecast_weeks == metadata["forecast_weeks"]
            assert_equal(json.loads((path / "final_state.json").read_text()), previous, "final_state")
            assert_equal(metadata["business_cost"], previous["cost"], "cost")
            if metadata["status"] != "complete":
                failures.append({"seed": seed, "arm": arm, "status": metadata["status"],
                                 "complete_weeks": metadata["complete_weeks"]})
            checks += conditional
            episodes += 1
    result = {"status": "passed", "attempted_episodes": episodes, "replayed_actual_weeks": replayed,
              "conditional_behavior_checks": checks, "failures": failures,
              "native_reference_tolerance": {"absolute": 1e-5, "relative": 1e-11},
              "paid_calls": 0, "source_snapshots_verified": True}
    (out / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    print(json.dumps(audit(parser.parse_args().out), indent=2))
