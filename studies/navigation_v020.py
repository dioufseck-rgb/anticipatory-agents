"""v0.20 two-model fork cohort and native file-bridge interface.

This driver mirrors the v0.19 driver.  The study is not frozen until `freeze`
is run on a reviewed protocol; `initialize` refuses to run before that.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets

from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.serialization import read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "experiments/navigation_v020_twomodel_spec.json"
FREEZE = ROOT / "experiments/navigation_v020_twomodel_freeze.json"
RUN_ROOT = ROOT / "runs/v020"
MAX_SUBMISSIONS = 100
PRIOR_FREEZES = ("experiments/navigation_v019_fork_freeze.json",)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def register():
    from anticipatory_agents.navigation_twomodel_registration import register as implementation
    implementation()


def verify():
    if not FREEZE.is_file():
        return {"matched": False, "mismatches": ["study is not frozen: " + str(FREEZE.relative_to(ROOT)) + " is absent"],
                "freeze_sha256": None, "study": "twomodel"}
    record = read_json(FREEZE)
    mismatches = [name for name, expected in record["files"].items()
                  if not (ROOT/name).is_file() or sha(ROOT/name) != expected]
    return {"matched": not mismatches, "mismatches": mismatches,
            "freeze_sha256": sha(FREEZE), "study": "twomodel"}


def require_freeze():
    result = verify()
    if not result["matched"]:
        raise ValueError("frozen source changed: " + ", ".join(result["mismatches"]))
    return result


def freeze():
    if FREEZE.exists() or (RUN_ROOT/"study.json").exists():
        raise ValueError("population already frozen or initialized")
    spec = read_json(SPEC)
    if spec["study"] != "twomodel" or len(spec["population"]) != 28:
        raise ValueError("invalid two-model population")
    names = set(PRIOR_FREEZES)
    for prior in PRIOR_FREEZES:
        for name, expected in read_json(ROOT/prior)["files"].items():
            if sha(ROOT/name) != expected:
                raise ValueError("prior frozen source was modified: " + name)
            names.add(name)
    names.update(spec["frozen_files"])
    names.update((str(SPEC.relative_to(ROOT)), "studies/navigation_v020.py"))
    write_json(FREEZE, {
        "study": "navigation-v0.20-twomodel", "created_utc": datetime.now(timezone.utc).isoformat(),
        "files": {name: sha(ROOT/name) for name in sorted(names)},
        "population_size": 28, "engineered_worlds": 14,
        "specification": str(SPEC.relative_to(ROOT)),
        "scope": "Prospective source, protocol, measures and predictions. Retain every assigned context and response attempt.",
    })
    return verify()


def initialize():
    frozen = require_freeze()
    if (RUN_ROOT/"study.json").exists():
        raise ValueError("population already initialized")
    spec = read_json(SPEC)
    register()
    rows = []
    for declared in spec["population"]:
        session = RUN_ROOT/("session-"+secrets.token_hex(5))
        bridge.start(session, config=declared["config"], provider="fresh_live_llm_context")
        instruction = ROOT/spec["instructions"]
        (session/"public/CONTROLLER.txt").write_bytes(instruction.read_bytes())
        factors = {k:copy.deepcopy(v) for k,v in declared.items() if k!="config"}
        metadata = {**factors, "study":"twomodel", "source_freeze_sha256":frozen["freeze_sha256"],
                    "controller_source":str(instruction.relative_to(ROOT)),
                    "controller_instructions_sha256":sha(instruction),
                    "cooperative_access_boundary":True, "fresh_context_required":True,
                    "history_acquisition":"scripted native commands, not live controller decisions"}
        write_json(session/"private/study_metadata.json",metadata)
        rows.append({**factors,"session":str(session.relative_to(ROOT))})
    result={"study":"twomodel","sessions":rows,"fresh_live_contexts":28,"engineered_worlds":14,
            "source_freeze_sha256":frozen["freeze_sha256"],
            "initialized_utc":datetime.now(timezone.utc).isoformat(),
            "scope":"Fresh conversational contexts under a cooperative public-only contract; no operating-system isolation claim."}
    write_json(RUN_ROOT/"study.json",result)
    return result


def session_identity(session):
    session=Path(session)
    metadata=read_json(session/"private/study_metadata.json")
    frozen=require_freeze()
    if metadata["study"]!="twomodel" or metadata["source_freeze_sha256"]!=frozen["freeze_sha256"]:
        raise ValueError("session study identity mismatch")
    source=ROOT/metadata["controller_source"]
    if sha(source)!=metadata["controller_instructions_sha256"] or sha(session/"public/CONTROLLER.txt")!=sha(source):
        raise ValueError("controller instructions changed")
    register()
    return metadata,frozen


def step(session,decision):
    session_identity(session)
    if len(list((Path(session)/"transcript").glob("attempt-*")))>=MAX_SUBMISSIONS:
        raise ValueError("submission limit reached; retain incomplete episode")
    return bridge.step(session,decision,provider="fresh_live_llm_context")


def view(session):
    # The full public packet is intentional: no analyst-selected evidence counts
    # or case labels are added to the controller's information.
    return read_json(Path(session)/"public/request.json")


def replay(session):
    metadata,frozen=session_identity(session)
    result=bridge.replay(session)
    result.update(source_freeze=frozen,controller_instructions_match=True,
                  study_identity_matches=True,study=metadata["study"])
    result["matched"]=result["matched"] and frozen["matched"]
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="mode",required=True)
    for name in ("freeze","verify","initialize"):
        subs.add_parser(name)
    for name in ("step","view","replay"):
        p=subs.add_parser(name);p.add_argument("--session",type=Path,required=True)
        if name=="step":p.add_argument("--decision",type=Path,required=True)
    args=parser.parse_args()
    if args.mode=="freeze":r=freeze()
    elif args.mode=="verify":r=verify()
    elif args.mode=="initialize":r=initialize()
    elif args.mode=="step":r=step(args.session,args.decision)
    elif args.mode=="view":r=view(args.session)
    else:r=replay(args.session)
    print(json.dumps(r,indent=2,allow_nan=False))
    if args.mode in ("verify","replay") and not r["matched"]:raise SystemExit(1)


if __name__=="__main__":main()
