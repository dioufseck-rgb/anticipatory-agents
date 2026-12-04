"""Freeze the contact pilot before any declared-case policy outcome."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.contact_cases import list_cases


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    target = ROOT/'experiment_plan_v08.json'
    if target.exists():
        raise SystemExit('Frozen design already exists; do not overwrite it.')
    audit = ROOT/'docs/CONTACT_PRELIVE_AUDIT.md'
    if not audit.is_file():
        raise SystemExit('Independent prelive audit is required.')
    verification = json.loads((ROOT/'validation/v08-prelive-tests.json').read_text())
    if not verification['successful'] or verification['declared_case_policy_outcomes_seen']:
        raise SystemExit('Prefreeze verification is not eligible.')
    sessions = []
    template = (ROOT/'docs/CONTACT_CONTROLLER_PROTOCOL.txt').read_text()
    for number, case in enumerate(list_cases(), 1):
        relative = f'live-contact/session-{number:02d}'
        session = ROOT/relative
        if (session/'private/initial_state.json').exists():
            raise SystemExit('A live session started before freeze.')
        session.mkdir(parents=True, exist_ok=True)
        assignment = session/'controller_assignment.txt'
        assignment.write_text(template.replace('{SESSION}', str(session)))
        launcher = session/'launcher_prompt.txt'
        launcher.write_text(f'You are a fresh controller with no inherited experiment history. Read {assignment} '
            'and complete your entire assigned episode through the black-box interface. '
            'Read only that assignment and your own public/ and responses/ files. '
            'Choose each decision yourself from current public evidence; never automate later choices. '
            'Do not inspect source, private files, transcripts, other sessions or evaluator material. '
            'At completion report actual public outcomes and the main model/route changes.\n')
        sessions.append({'session': relative, 'case_id': case['id'], 'scenario': case['scenario'],
                         'assignment_sha256': sha(assignment), 'launcher_prompt_sha256': sha(launcher)})
    names = ['anticipatory_agents/__init__.py', 'anticipatory_agents/energy_agent.py',
             'anticipatory_agents/energy_models.py', 'anticipatory_agents/energy_planner.py',
             'anticipatory_agents/energy_world.py', 'anticipatory_agents/experiment_contact.py',
             'docs/CONTACT_CONTROLLER_PROTOCOL.txt', 'docs/CONTACT_DESIGN.md',
             'docs/CONTACT_PRELIVE_AUDIT.md', 'design_v08.json', 'scripts/freeze_contact.py',
             'validation/v08-prelive-tests.json', 'validation/v08-prelive-tests.log']
    names += [p.relative_to(ROOT).as_posix() for p in (ROOT/'anticipatory_agents').glob('contact_*.py')]
    names += [p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').glob('test_contact_*.py')]
    plan = {'schema': 'contact-freeze-v0.8', 'frozen_at_utc': datetime.now(timezone.utc).isoformat(),
            'no_declared_case_policy_outcomes_seen_before_freeze': True,
            'design': json.loads((ROOT/'design_v08.json').read_text()), 'cases': list_cases(),
            'prior_release_sha256': sha(ROOT/'history/anticipatory-agents-v0.7.zip'),
            'source_sha256': {name: sha(ROOT/name) for name in sorted(set(names))},
            'sessions': sessions, 'prelive_verification': verification,
            'environment': {'python': platform.python_version(), 'runtime_dependencies': 'Python standard library'},
            'controller_context': {'fresh_contexts': 4, 'is_security_sandbox': False,
                                   'token_usage_measured': False, 'generation_seed_controlled': False,
                                   'model_version_independently_verified': False,
                                   'pure_inference_latency_measured': False}}
    target.write_text(json.dumps(plan, indent=2, sort_keys=True)+'\n')
    print(json.dumps({'frozen_plan': str(target), 'sha256': sha(target),
                      'source_files': len(plan['source_sha256']), 'sessions': len(sessions)}, indent=2))


if __name__ == '__main__':
    main()
