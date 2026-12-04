#!/usr/bin/env python3
"""Compare the configured V0.9 runtime with the retained V0.8 implementation.

This is a refactor check, not a new LLM experiment. It reuses the original raw
responses and checks every complete state, public packet, result, and artifact
against both the independent old implementation and the recorded experiment.
The old wire parser is used for historical responses; the new session parser
has its own tests. No packet IDs, solver identities, or predictions are patched.

Usage:
    python scripts/validate_consolidation.py
    python scripts/validate_consolidation.py --reference /path/to/v0.8

The default reference is history/anticipatory-agents-v0.8.zip. A sibling V0.8
directory is accepted during development. The package is loaded under a fresh
module name, so its operations cannot accidentally call the refactored agents.
"""

from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib
import importlib.util
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import sys
import tempfile
from collections import Counter
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
V08_ARCHIVE_SHA256 = "30ccd2232b70dc601aca20ad79f50283bc52f15fc63725cf2c642ed6f69834bc"
DOMAINS = {"energy": "facility", "navigation": "navigation", "contact": "contact"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def first_difference(actual, expected, path="$"):
    if type(actual) is not type(expected):
        return {"path": path, "actual": repr(actual)[:240], "expected": repr(expected)[:240]}
    if isinstance(actual, dict):
        if set(actual) != set(expected):
            return {"path": path, "actual_keys": sorted(actual), "expected_keys": sorted(expected)}
        for key in sorted(actual):
            found = first_difference(actual[key], expected[key], path + "." + key)
            if found:
                return found
    elif isinstance(actual, list):
        if len(actual) != len(expected):
            return {"path": path, "actual_length": len(actual), "expected_length": len(expected)}
        for index, (left, right) in enumerate(zip(actual, expected)):
            found = first_difference(left, right, f"{path}[{index}]")
            if found:
                return found
    elif actual != expected:
        return {"path": path, "actual": repr(actual)[:240], "expected": repr(expected)[:240]}
    return None


class Mismatch(AssertionError):
    def __init__(self, label, actual, expected):
        self.detail = {"check": label, "difference": first_difference(actual, expected),
                       "actual_sha256": digest(actual), "expected_sha256": digest(expected)}
        super().__init__(canonical(self.detail))


def equal(label, actual, expected):
    # Canonical JSON also distinguishes 1 from 1.0 and retains every field.
    if canonical(actual) != canonical(expected):
        raise Mismatch(label, actual, expected)


class Store:
    """Read-only relative-path view over a directory or a release archive."""

    def __init__(self, source):
        self.root = source if isinstance(source, Path) and source.is_dir() else None
        self.archive = None if self.root else ZipFile(source)
        self.prefix = ""
        if self.archive:
            names = [n for n in self.archive.namelist() if not n.endswith("/")]
            for name in names:
                self.safe(name)
            if not names:
                raise ValueError("empty reference archive")
            tops = {name.split("/")[0] for name in names}
            if len(tops) == 1 and all("/" in name for name in names):
                self.prefix = next(iter(tops)) + "/"

    @staticmethod
    def safe(name):
        p = PurePosixPath(name)
        if p.is_absolute() or ".." in p.parts or "\\" in name:
            raise ValueError("unsafe release member: " + name)

    def paths(self):
        if self.root:
            return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        return sorted(n[len(self.prefix):] for n in self.archive.namelist() if not n.endswith("/"))

    def read(self, name):
        self.safe(name)
        return ((self.root / name).read_bytes() if self.root else
                self.archive.read(self.prefix + name))

    def json(self, name):
        return json.loads(self.read(name))

    def close(self):
        if self.archive:
            self.archive.close()


def source_identity(store):
    """Check retained package bytes against the original release manifest."""
    manifest = store.json("MANIFEST.json")
    if manifest.get("version") not in ("0.8", "0.8.0", "v0.8"):
        raise ValueError("reference manifest is not the V0.8 release")
    files = [entry for entry in manifest["files"]
             if entry["path"].startswith("anticipatory_agents/") and entry["path"].endswith(".py")]
    if not files:
        raise ValueError("reference manifest contains no package source")
    for entry in files:
        content = store.read(entry["path"])
        if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("reference source differs from retained release: " + entry["path"])
    return {"version": manifest["version"], "verified_source_files": len(files),
            "source_entries_sha256": digest(files),
            "manifest_sha256": hashlib.sha256(store.read("MANIFEST.json")).hexdigest()}


@contextmanager
def old_package(reference):
    reference = Path(reference).resolve()
    if reference.is_file():
        archive_hash = hashlib.sha256(reference.read_bytes()).hexdigest()
        if archive_hash != V08_ARCHIVE_SHA256:
            raise ValueError("reference archive is not the exact retained V0.8 archive")
    else:
        archive_hash = None
    store = Store(reference)
    alias = "_consolidation_reference_v08"
    with tempfile.TemporaryDirectory(prefix="anticipatory-v08-reference-") as temporary:
        identity = source_identity(store)
        identity["archive_sha256"] = archive_hash
        package_path = Path(temporary) / "anticipatory_agents"
        for name in store.paths():
            if name.startswith("anticipatory_agents/") and name.endswith(".py"):
                path = Path(temporary) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(store.read(name))
        spec = importlib.util.spec_from_file_location(alias, package_path / "__init__.py",
                                                      submodule_search_locations=[str(package_path)])
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
        try:
            if module.__version__ != "0.8.0":
                raise ValueError("reference package is not V0.8")
            agents = {domain: importlib.import_module(alias + "." + prefix + "_agent")
                      for domain, prefix in DOMAINS.items()}
            bridges = {domain: importlib.import_module(alias + "." + prefix + "_bridge")
                       for domain, prefix in DOMAINS.items()}
            yield store, agents, bridges, identity
        finally:
            for name in list(sys.modules):
                if name == alias or name.startswith(alias + "."):
                    del sys.modules[name]
            store.close()


def historical_sessions(store, found=None, depth=0):
    """Locate the three generations; do not descend into older unrelated work."""
    found = set() if found is None else found
    paths = store.paths()
    for domain, prefix in DOMAINS.items():
        if domain in found:
            continue
        starts = [p for p in paths if p.startswith("live-" + prefix + "/")
                  and p.endswith("/private/initial_state.json")]
        for initial in starts:
            session_path = initial.removesuffix("/private/initial_state.json")
            attempt_dirs = sorted({p.rsplit("/", 1)[0] for p in paths
                                   if p.startswith(session_path + "/transcript/attempt-")
                                   and p.endswith("/request.json")})
            attempts = []
            for attempt in attempt_dirs:
                attempts.append({"id": attempt.rsplit("/", 1)[-1],
                                 "request": store.json(attempt + "/request.json"),
                                 "raw": store.read(attempt + "/response.txt"),
                                 "metadata": store.json(attempt + "/metadata.json"),
                                 "result": store.json(attempt + "/result.json"),
                                 "decision": (store.json(attempt + "/decision.json")
                                              if attempt + "/decision.json" in paths else None)})
            artifacts = {name: store.json(session_path + "/" + name) for name in (
                "private/state.json", "private/evaluation.json", "public/request.json",
                "public/observations.json", "public/episode.json", "public/last_result.json")}
            yield {"domain": domain, "session": session_path,
                   "initial": store.json(initial), "attempts": attempts, "artifacts": artifacts}
        if starts:
            found.add(domain)
    if found == set(DOMAINS):
        return
    if depth >= 3:
        raise ValueError("could not find all three historical experiment generations")
    for name in paths:
        if name.startswith("history/") and name.endswith(".zip"):
            child = Store(BytesIO(store.read(name)))
            try:
                yield from historical_sessions(child, found, depth + 1)
            finally:
                child.close()
            if found == set(DOMAINS):
                return


def runtime_raw(runtime, state, raw, parser):
    """Submit the original wire decision to the new runtime without rebinding."""
    try:
        decision = parser(raw.decode("utf-8"))
        updated, result = runtime.apply_decision(state, decision)
        return updated, {"accepted": True, "result": result}, decision
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError) as error:
        updated = copy.deepcopy(state)
        updated["invalid_decisions"].append({"at_decision": state["decision_index"],
            "error": str(error), "response_sha256": hashlib.sha256(raw).hexdigest()})
        return updated, {"accepted": False, "error": str(error)}, None


def check_session(record, runtime, old_agent, old_bridge):
    old = copy.deepcopy(record["initial"])
    current = copy.deepcopy(record["initial"])
    counts = Counter()
    actions = Counter()
    checks = 0
    report = {"domain": record["domain"], "session": record["session"],
              "attempts_available": len(record["attempts"]), "matched": False,
              "comparison": "exact canonical JSON; no packet rebinding or field removal"}

    def check(label, actual, expected):
        nonlocal checks
        equal(label, actual, expected)
        checks += 1

    try:
        check("initial public packet", runtime.packet(current), old_agent.packet(old))
        final_result = None
        for attempt in record["attempts"]:
            tag = attempt["id"]
            request = runtime.packet(current)
            check(tag + " frozen/current request", request, old_agent.packet(old))
            check(tag + " recorded request", request, attempt["request"])
            check(tag + " recorded request hash", digest(request), attempt["metadata"]["request_sha256"])
            check(tag + " recorded response hash", hashlib.sha256(attempt["raw"]).hexdigest(),
                  attempt["metadata"]["response_sha256"])
            old, old_result, old_decision = old_bridge._apply_raw(old, attempt["raw"])
            current, result, decision = runtime_raw(runtime, current, attempt["raw"], old_bridge._parse_json)
            check(tag + " complete successor state", current, old)
            check(tag + " frozen/current result", result, old_result)
            check(tag + " recorded result", result, attempt["result"])
            check(tag + " frozen/current decision", decision, old_decision)
            check(tag + " recorded decision", decision, attempt["decision"])
            check(tag + " recorded acceptance", result["accepted"], attempt["metadata"]["accepted"])
            check(tag + " recorded public episode hash", digest(runtime.public_episode(current)),
                  attempt["metadata"]["post_episode_sha256"])
            check(tag + " public episode", runtime.public_episode(current), old_agent.public_episode(old))
            counts["accepted" if result["accepted"] else "rejected"] += 1
            if decision:
                actions[decision["action"]] += 1
            final_result = result
        expected = record["artifacts"]
        for label, value in (("private/state.json", current),
                             ("private/evaluation.json", runtime.summary(current, evaluator=True)),
                             ("public/request.json", runtime.packet(current)),
                             ("public/episode.json", runtime.public_episode(current)),
                             ("public/last_result.json", final_result)):
            check("final recorded " + label, value, expected[label])
        observations = old_agent.history(current) if record["domain"] == "energy" else current["observations"]
        check("final recorded observations", observations, expected["public/observations.json"])
        report.update(matched=True, final_state_sha256=digest(current),
                      public_episode_sha256=digest(runtime.public_episode(current)),
                      summary=runtime.summary(current), failure=None)
    except Mismatch as error:
        report["failure"] = error.detail
    except Exception as error:
        report["failure"] = {"error_type": type(error).__name__, "error": str(error)}
    report.update(accepted_decisions=counts["accepted"], rejected_decisions=counts["rejected"],
                  exact_checks=checks, actions=dict(sorted(actions.items())))
    return report


def default_reference():
    candidates = (ROOT / "history/anticipatory-agents-v0.8.zip",
                  ROOT.parent / "anticipatory-agents-v0.8")
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("provide --reference or retain history/anticipatory-agents-v0.8.zip")


def validate(reference=None):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from anticipatory_agents.runtime import AgentRuntime

    with old_package(default_reference() if reference is None else reference) as (store, agents, bridges, identity):
        sessions = []
        runtimes = {domain: AgentRuntime.from_config(domain) for domain in DOMAINS}
        for record in historical_sessions(store):
            domain = record["domain"]
            sessions.append(check_session(record, runtimes[domain], agents[domain], bridges[domain]))
    expected_counts = {"energy": 6, "navigation": 8, "contact": 4}
    actual_counts = dict(Counter(s["domain"] for s in sessions))
    complete = actual_counts == expected_counts
    current_sources = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted((ROOT / "anticipatory_agents").rglob("*.py"))}
    return {"schema": "anticipatory-consolidation-validation-v0.9", "generated_at_utc":
            datetime.now(timezone.utc).isoformat(), "matched": complete and all(s["matched"] for s in sessions),
            "reference": identity, "runtime_source_sha256": digest(current_sources),
            "runtime_sources": current_sources, "historical_session_counts": actual_counts,
            "expected_historical_session_counts": expected_counts, "coverage_complete": complete,
            "accepted_decisions": sum(s["accepted_decisions"] for s in sessions),
            "rejected_decisions": sum(s["rejected_decisions"] for s in sessions),
            "exact_checks": sum(s["exact_checks"] for s in sessions),
            "fresh_llm_inference": False,
            "claims": ["All original decision packet IDs are submitted unchanged.",
                       "Complete successor states are compared to an independent frozen implementation.",
                       "Requests, results, episode hashes and final artifacts are compared to original recordings.",
                       "The original parser interprets historical wire responses; new parser tests are separate.",
                       "This validates refactor equivalence for the recorded trajectories, not all possible policies."],
            "sessions": sessions}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "validation/v09-equivalence.json")
    args = parser.parse_args(argv)
    result = validate(args.reference)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(args.output)
    print(json.dumps({key: result[key] for key in ("matched", "historical_session_counts",
          "accepted_decisions", "rejected_decisions", "exact_checks", "fresh_llm_inference")}, sort_keys=True))
    if not result["matched"]:
        print(json.dumps([s for s in result["sessions"] if not s["matched"]], indent=2, sort_keys=True))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
