"""Freeze/export Depot-0 evidence. Only the records differ within each pair."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from .worlds import PACKET_IDS, family, historical_records

PAIR_IDS = (('P104', 'P308'), ('P217', 'P429'))  # evaluator/controller only
PUBLIC_KEYS = {'question', 'procedures', 'targets', 'costs', 'resources',
               'planning_request', 'decision_choices', 'records'}
FORBIDDEN_KEYS = {'oracle', 'best_cost', 'best_actions', 'action_costs', 'seed',
                  'scenario', 'probability', 'revisit_rate', 'failure_rate',
                  'hidden_rules', 'correct_action', 'intended_method', 'variant'}
FORBIDDEN_TEXT = ('/workspace/', 'studies.', 'EVALUATOR_ONLY', '_PRIVATE', 'sk-proj-')

QUEUE = {
    'question': 'Do we need a second technician?',
    'procedures': [
        'Work is handled in order received. Each technician serves one job at a time. Started work is not interrupted.',
        'A job may start only if it can finish before the desk closes. Past openings were sometimes delayed; the proposed roster opens on time.',
        'Treat the attached records as the available evidence for the coming representative shift. Its individual arrivals have not yet been booked.',
    ],
    'targets': {'completion_allowance_hours_from_receipt': 3.25, 'all_jobs_should_finish': True},
    'costs': {'unit': 'business cost units per representative shift',
              'additional_technician': 24., 'late_job_hour': 10., 'unfinished_job': 1000.,
              'objective': 'Additional staffing expense plus the sum of each job\'s late hours times the late-hour charge, plus unfinished-job charges.'},
    'resources': {'current_technicians': 1, 'available_second_technician': 1,
                  'opening_hour': 0., 'closing_hour': 12.},
    'planning_request': {'expected_jobs_per_shift': 8,
                         'work_standard_hours_per_job': 1.,
                         'decision_horizon': 'The coming representative shift, before its arrivals are known'},
    'decision_choices': ['keep_one', 'add_second'],
}
BACKLOG = {
    'question': 'Can we defer this maintenance for a quarter?',
    'procedures': [
        'Unfinished work stays in the register. Scheduled and corrective work added during a month are recorded separately.',
        'Choose between retaining the annual plan and cancelling purchased capacity in months 1, 2 and 3. Months 4 through 12 are unchanged; no catch-up capacity is purchased.',
        'Available monthly capacity is used on open work. The records describe completed earlier programmes; the current register below starts a new programme.',
    ],
    'targets': {'assessment_month': 12, 'reporting_unit': 'standard maintenance work package'},
    'costs': {'unit': 'business cost units over twelve months',
              'purchased_capacity_unit': 2., 'month_end_open_work_unit': .05,
              'new_corrective_work_unit': 1., 'year_end_open_work_unit': .5,
              'objective': 'Sum purchased capacity expense, month-end open-work charges and new corrective-work charges for twelve months, then add the year-end open-work charge.'},
    'resources': {'monthly_purchased_capacity': 12.},
    'planning_request': {'opening_work': 1., 'scheduled_work_by_month': [10.]*12,
                         'decision_horizon': 'Twelve months'},
    'decision_choices': ['retain_plan', 'defer_quarter'],
}


def encode(v):
    return json.dumps(v, sort_keys=True, indent=2, allow_nan=False)+'\n'


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def public_packet(packet_id, *, seed=8100):
    packet = deepcopy(QUEUE if family(packet_id) == 'queue' else BACKLOG)
    records = historical_records(packet_id, seed=seed)
    packet['records'] = records[:12] if family(packet_id) == 'queue' else records[:18]
    validate_public(packet)
    return packet


def validate_public(packet):
    if not isinstance(packet, dict) or set(packet) != PUBLIC_KEYS:
        raise ValueError('packet schema')
    if packet['question'] not in (QUEUE['question'], BACKLOG['question']):
        raise ValueError('question wording')
    if re.search(r'\b(simulat\w*|models?|DEVS|DTSS|feedback|stochastic|oracle)\b', encode(packet), re.I):
        raise ValueError('method or evaluator cue')
    def walk(value):
        if isinstance(value, dict):
            if set(value) & FORBIDDEN_KEYS or any('_PRIVATE' in key for key in value):
                raise ValueError('private field')
            for v in value.values(): walk(v)
        elif isinstance(value, list):
            for v in value: walk(v)
        elif isinstance(value, str) and any(marker in value for marker in FORBIDDEN_TEXT):
            raise ValueError('private text')
    walk(packet)
    template = QUEUE if packet['question'] == QUEUE['question'] else BACKLOG
    if {k:v for k,v in packet.items() if k != 'records'} != template:
        raise ValueError('non-record evidence changed')
    if not isinstance(packet['records'], list) or not packet['records']:
        raise ValueError('empty records')
    queue = packet['question'] == QUEUE['question']
    expected = ({'period','technicians_on_duty','desk_opened_at','desk_closed_at','work_orders'}
                if queue else {'period','programme','opening_work','scheduled_work_added',
                               'corrective_work_added','capacity_purchased','work_finished','closing_work'})
    previous=0
    for row in packet['records']:
        if not isinstance(row,dict) or set(row) != expected:
            raise ValueError('operating record schema')
        if type(row['period']) is not int or row['period']<=previous:
            raise ValueError('record chronology')
        previous=row['period']
        if queue:
            if not isinstance(row['work_orders'],list) or len(row['work_orders'])!=8:
                raise ValueError('work order count')
            for job in row['work_orders']:
                if set(job)!={'job','received_at','started_at','finished_at','promised_by'}:
                    raise ValueError('work order schema')
    return True


def matched_pair_check(packets):
    for a,b in PAIR_IDS:
        if packets[a]['question'] != packets[b]['question']:
            raise AssertionError('unmatched manager question')
        left={k:v for k,v in packets[a].items() if k!='records'}
        right={k:v for k,v in packets[b].items() if k!='records'}
        if left != right or packets[a]['records'] == packets[b]['records']:
            raise AssertionError('pair must differ in records only')
    return True


def generate(root, *, seed=8100):
    root=Path(root);root.mkdir(parents=True, exist_ok=False)
    private=root/'evaluator_only';private.mkdir()
    packets={i:public_packet(i, seed=seed) for i in PACKET_IDS}
    matched_pair_check(packets)
    heldout={}
    for i,packet in packets.items():
        directory=root/i/'public';directory.mkdir(parents=True)
        (directory/'packet.json').write_text(encode(packet), encoding='utf-8')
        all_records=historical_records(i, seed=seed)
        cutoff=len(packet['records'])
        heldout[i]=all_records[cutoff:]
        assert max(r['period'] for r in packet['records']) < min(r['period'] for r in heldout[i])
    (private/'heldout.json').write_text(encode(heldout), encoding='utf-8')
    (private/'design.json').write_text(encode({
        'seed':seed, 'pair_ids':PAIR_IDS,
        'scope':'Four synthetic development problems; repeated LLM runs are not independent environments',
        'historical_policies':'Queue: one technician with on-time, quarter-hour and half-hour delayed opening in fixed rotation; maintenance: fixed six-month capacity programme',
        'future_queue_information':'Individual future arrivals and hidden scenario probabilities are not exported',
        'heldout_role':'Evidence qualification only; never feedback to the decision agent',
        'method_labels_not_exported':True,
    }), encoding='utf-8')
    (root/'freeze.json').write_text(encode({'files':{str(p.relative_to(root)):digest(p)
        for p in sorted(root.rglob('*')) if p.is_file()}}), encoding='utf-8')
    return {'root':str(root),'packet_ids':list(PACKET_IDS),'freeze_sha256':digest(root/'freeze.json')}


def verify(root):
    root=Path(root)
    expected=json.loads((root/'freeze.json').read_text())['files']
    actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p!=root/'freeze.json'}
    if actual != set(expected): raise ValueError('packet file set changed')
    for name,checksum in expected.items():
        p=root/name
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()) or digest(p)!=checksum:
            raise ValueError('packet changed')
    return True


def load_public(root, packet_id):
    if packet_id not in PACKET_IDS: raise ValueError('unknown packet')
    verify(root)
    packet=json.loads((Path(root)/packet_id/'public'/'packet.json').read_text())
    validate_public(packet)
    return packet
