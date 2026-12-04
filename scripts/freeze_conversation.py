#!/usr/bin/env python3
"""Prospective source/protocol freeze for the V0.11 dyadic conversation pilot."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
from anticipatory_agents.serialization import digest,read_json,write_json

FREEZE=ROOT/'experiments/conversation_freeze.json'


def source_paths():
    paths=list((ROOT/'anticipatory_agents').glob('*.py'))
    paths+=list((ROOT/'tests').glob('*.py'))
    paths+=list((ROOT/'configs').glob('*.json'))
    paths+=[ROOT/name for name in (
        'scripts/freeze_conversation.py','scripts/run_conversation_pilot.py',
        'scripts/run_configurations.py','scripts/validate_consolidation.py','scripts/replay_history.py',
        'examples/periodic_controller.py','requirements-runtime.txt',
        'docs/CONVERSATION_CONTROLLER_INSTRUCTIONS.txt',
        'docs/CONVERSATION_PARTNER_INSTRUCTIONS.txt',
        'docs/CONVERSATION_DESIGN.md','docs/CONVERSATION_PRELIVE_AUDIT.md',
        'experiments/conversation_protocol.json','experiments/conversation_cases.json')]
    return sorted(paths)


def hashes():
    return {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths()}


def verify():
    frozen=read_json(FREEZE);current=hashes()
    changed=sorted(n for n in set(current)|set(frozen['files']) if current.get(n)!=frozen['files'].get(n))
    original=read_json(ROOT/'validation/v011-original-core.json')
    core_changed=[n for n,h in original['unchanged_shared_files'].items() if current.get(n)!=h]
    return {'matched':not changed and not core_changed,
            'freeze_sha256':hashlib.sha256(FREEZE.read_bytes()).hexdigest(),
            'source_set_sha256':digest(current),'file_count':len(current),
            'changed_files':changed,'changed_core_files':core_changed,
            'created_at_utc':frozen['created_at_utc']}


def require_verified():
    result=verify()
    if not result['matched']:raise ValueError('Frozen experiment source differs: '+json.dumps(result))
    return result


def create():
    if FREEZE.exists():raise ValueError('Freeze already exists; never overwrite prospective provenance')
    if any((ROOT/'live-conversation-v0.11').glob('*/transcript/attempt-*')):
        raise ValueError('Live attempts exist before the proposed source freeze')
    tests=read_json(ROOT/'validation/v011-prelive-tests.json')
    historical=read_json(ROOT/'validation/v011-historical-replay.json')
    if not tests['wasSuccessful'] or tests['failures'] or tests['errors']:raise ValueError('Test gate failed')
    if not historical['matched']:raise ValueError('Historical replay gate failed')
    from anticipatory_agents.conversation_cases import get_case
    write_json(ROOT/'experiments/conversation_cases.json',{s:get_case(s) for s in ('depth','variety')})
    current=hashes();original=read_json(ROOT/'validation/v011-original-core.json')
    if any(current[n]!=h for n,h in original['unchanged_shared_files'].items()):raise ValueError('Shared core differs')
    value={'schema':'conversation-prelive-freeze-v0.11','created_at_utc':datetime.now(timezone.utc).isoformat(),
           'fresh_conversations_started':0,'files':current,'source_set_sha256':digest(current),
           'prelive_tests':tests,'historical_replay':historical,
           'prior_archive_sha256':original['prior_archive_sha256'],
           'scope':'Source, cases, actors and judge contracts frozen before fresh dialogue; report and packaging may be authored later.'}
    write_json(FREEZE,value)
    return verify()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verify',action='store_true')
    args=parser.parse_args();result=verify() if args.verify else create()
    print(json.dumps(result,indent=2));raise SystemExit(0 if result['matched'] else 1)
