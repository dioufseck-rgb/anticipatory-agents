"""Portable verification of frozen navigation recordings.

The frozen journal also checks the human-readable controller instruction file,
which contains the original absolute workspace/session paths. A moved bundle
therefore raises a path-only instruction mismatch in the original verifier.
This wrapper verifies the same frozen instruction template against the recorded
original path bindings. It neither edits a recording nor rewrites a source hash.
Every other native replay comparison remains mandatory.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies import navigation_v013 as study


def verify_recorded_instructions(session):
    session = Path(session).resolve()
    text = (session / "public/CONTROLLER.txt").read_text(encoding="utf-8")
    roots = [line[len("Project working directory: "):] for line in text.splitlines()
             if line.startswith("Project working directory: ")]
    sessions = [line[len("Your session directory: "):] for line in text.splitlines()
                if line.startswith("Your session directory: ")]
    if len(roots) != 1 or len(sessions) != 1:
        return {"matched": False, "reason": "Missing or duplicated recorded path bindings"}
    original_root, original_session = Path(roots[0]), Path(sessions[0])
    if (not original_root.is_absolute() or not original_session.is_absolute()
            or original_session != original_root / "runs" / "v013" / session.name):
        return {"matched": False, "reason": "Recorded session does not match its original study layout"}
    template = (ROOT / "docs/V013_CONTROLLER.txt").read_text(encoding="utf-8")
    expected = template.replace("{ROOT}", str(original_root)).replace("{SESSION}", str(original_session))
    return {"matched": text == expected,
            "path_relocation_only": text == expected and (original_root != ROOT or original_session != session),
            "original_root": str(original_root), "original_session": str(original_session)}


def portable_replay(session, *, twin=False):
    session = Path(session).resolve()
    result = study.replay(session, twin=twin)
    instructions = verify_recorded_instructions(session)
    if "controller_instructions" in result["mismatches"] and instructions["matched"]:
        result["mismatches"].remove("controller_instructions")
    if not instructions["matched"] and "controller_instructions" not in result["mismatches"]:
        result["mismatches"].append("controller_instructions")
    result["instruction_verification"] = instructions
    result["matched"] = not result["mismatches"] and result["source_freeze"]["matched"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--twin", action="store_true")
    args = parser.parse_args()
    if args.all:
        rows = study.read_json(study.STUDY_ROOT / "study.json")["sessions"]
        values = [{"session": row["session"], "replay": portable_replay(ROOT / row["session"]),
                   "twin": portable_replay(ROOT / row["session"], twin=True) if row["condition"] == "trapped" else None}
                  for row in rows]
        print(json.dumps(values, indent=2))
        if not all(v["replay"]["matched"] and (v["twin"] is None or v["twin"]["matched"]) for v in values):
            raise SystemExit(1)
    elif args.session:
        result = portable_replay(args.session, twin=args.twin)
        print(json.dumps(result, indent=2))
        if not result["matched"]: raise SystemExit(1)
    else:
        parser.error("choose --session or --all")


if __name__ == "__main__":
    main()
