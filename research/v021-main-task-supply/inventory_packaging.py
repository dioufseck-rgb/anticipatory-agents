"""Static candidate supply inventory; never executes project or test code.

Eligibility flags here are screening aids, not Q1--Q8 qualification certificates.
Dates are committer timestamps; author timestamps are retained separately.
"""
from __future__ import annotations

import argparse
import ast
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

PILOT_PRS = {1316, 1332, 1384, 1485, 1462, 1510}
APPENDIX = {
    "serialisation_round_trip": [1316, 1213, 1356, 1510],
    "pickle_copy_state": [1242, 1328, 1462, 1504, 1548],
    "exception_contract": [1301, 1265, 1319, 1241, 1238, 1332, 1450, 1554],
    "malformed_input": [1244, 1297, 1329, 1345, 1351, 1379, 1382, 1430, 1507, 1481, 1403, 1384],
    "prerelease_policy": [1306, 1511, 1522],
    "error_aggregation": [1302, 1268, 1411, 1492],
    "normalisation": [1310, 1330, 1412, 1519],
    "explicitly_empty": [1349, 1362, 1360],
    "anchored_filenames": [1341, 1427, 1446, 1436],
}


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True)


def read_blob(repo, revision, path):
    result = subprocess.run(["git", "show", f"{revision}:{path}"], cwd=repo,
                            text=True, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def functions(source):
    if source is None:
        return {}, None
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {}, str(exc)
    result = {}
    def visit(node, prefix=""):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{prefix}.{child.name}".lstrip(".")
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                    item = {
                        "start": start, "end": child.end_lineno,
                        "source": "\n".join(source.splitlines()[start - 1:child.end_lineno]),
                    }
                    if name in result:
                        result[name]["source"] += "\n\n" + item["source"]
                        result[name]["end"] = item["end"]
                    else:
                        result[name] = item
                visit(child, name)
            else:
                visit(child, prefix)
    visit(tree)
    return result, None


def inventory(repo):
    rows = []
    commits = git(repo, "log", "--no-merges", "--reverse", "--format=%H%x09%P%x09%cI%x09%aI%x09%s")
    for line in commits.splitlines():
        sha, parents, committed, authored, subject = line.split("\t", 4)
        committed_utc = datetime.fromisoformat(committed).astimezone(timezone.utc).isoformat()
        if not "2026-01-01" <= committed_utc < "2026-12-03":
            continue
        parent_list = parents.split()
        if len(parent_list) != 1:
            continue
        base = parent_list[0]
        changes = []
        for record in git(repo, "diff", "--numstat", base, sha).splitlines():
            added, removed, path = record.split("\t", 2)
            changes.append({"path": path, "added": int(added) if added.isdigit() else None,
                            "removed": int(removed) if removed.isdigit() else None})
        src = [c for c in changes if c["path"].startswith("src/packaging/")]
        tests = [c for c in changes if c["path"].startswith("tests/")]
        if not src or not tests:
            continue
        functions_changed, added_functions, parse_errors = [], [], []
        for change in src:
            path = change["path"]
            if not path.endswith(".py"):
                continue
            before, e1 = functions(read_blob(repo, base, path))
            after, e2 = functions(read_blob(repo, sha, path))
            if e1 or e2:
                parse_errors.append({"path": path, "base": e1, "fix": e2})
                continue
            for name, function in before.items():
                if name not in after or function["source"] != after[name]["source"]:
                    functions_changed.append({"id": f"{path}::{name}", "path": path, "qualname": name,
                                              "base_start": function["start"], "base_end": function["end"],
                                              "removed": name not in after})
            added_functions.extend({"path": path, "qualname": name} for name in after.keys() - before.keys())
        pr_match = re.search(r"\(#(\d+)\)\s*$", subject)
        pr = int(pr_match.group(1)) if pr_match else None
        churn = sum((c["added"] or 0) + (c["removed"] or 0) for c in src)
        rows.append({
            "commit": sha, "base": base, "committed": committed, "committed_utc": committed_utc, "authored": authored,
            "subject": subject, "pr": pr, "url": f"https://github.com/pypa/packaging/commit/{sha}",
            "source_churn": churn, "source_changes": src, "test_changes": tests,
            "other_changes": [c for c in changes if c not in src and c not in tests],
            "starts_fix": subject.lower().startswith("fix"),
            "word_fix": bool(re.search(r"\bfix(?:es)?\b", subject, re.I)),
            "excluded_pilot": pr in PILOT_PRS,
            "appendix_kinds_subject_only": [kind for kind, prs in APPENDIX.items() if pr in prs],
            "existing_base_functions_changed": functions_changed,
            "added_functions": sorted(added_functions, key=lambda x: (x["path"], x["qualname"])),
            "q8_static_support": bool(functions_changed) and not parse_errors,
            "parse_errors": parse_errors,
            "qualification_status": "unqualified_static_screen_only",
        })
    return sorted(rows, key=lambda x: (x["committed_utc"], x["commit"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = inventory(args.repository)
    args.output.mkdir(parents=True, exist_ok=True)
    data = {"schema": "packaging-steward-static-supply-v1", "repository": "pypa/packaging",
            "head": git(args.repository, "rev-parse", "HEAD").strip(),
            "window": ["2026-01-01T00:00:00Z", "2026-12-02T23:59:59Z"],
            "date_field": "committer", "pilot_excluded_prs": sorted(PILOT_PRS),
            "qualification_claim": "None. No tests, probes or alternative solutions were executed.",
            "source_churn_definition": "Source additions plus deletions, including imports, comments and blank lines; not semantic executable-line count.",
            "function_comparison": "path::qualname identities; existing qualified AST function names with changed source segments, including signatures/function decorators or deletion. Nested-function edits can mark their enclosing function too. Repeated qualified names (properties/overloads) are grouped in source order. Class decorators, class-level assignments and module-level changes are outside this literal existing-function-edit screen. Parse errors prevent a positive Q8 flag.",
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "candidates": rows}
    (args.output / "static_inventory.json").write_text(json.dumps(data, indent=2) + "\n")
    fields = ["committed_utc", "committed", "authored", "pr", "commit", "base", "subject", "source_churn",
              "starts_fix", "excluded_pilot", "q8_static_support", "appendix_kinds_subject_only"]
    with (args.output / "static_inventory.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            clean = {key: row[key] for key in fields}
            clean["appendix_kinds_subject_only"] = ";".join(clean["appendix_kinds_subject_only"])
            writer.writerow(clean)
    summary = {}
    for period, predicate in [("jan_jun", lambda r: r["committed_utc"] < "2026-07-01"),
                              ("jul_dec", lambda r: r["committed_utc"] >= "2026-07-01")]:
        sub = [r for r in rows if predicate(r)]
        fix = [r for r in sub if r["starts_fix"]]
        summary[period] = {"source_test_commits": len(sub), "starts_fix": len(fix),
                           "starts_fix_churn_ge_10": sum(r["source_churn"] >= 10 for r in fix),
                           "nonpilot_fix_churn_ge_10_q8": sum(not r["excluded_pilot"] and r["source_churn"] >= 10 and r["q8_static_support"] for r in fix)}
    summary["appendix"] = {kind: [{"pr": r["pr"], "churn": r["source_churn"],
                                   "pilot": r["excluded_pilot"], "q8": r["q8_static_support"]}
                                  for r in rows if kind in r["appendix_kinds_subject_only"]]
                           for kind in APPENDIX}
    (args.output / "static_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
