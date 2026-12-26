"""Data-only D1 depot export; private cases and answer metadata stay outside.

This generator does not execute generated code or contact an LLM. Text scanning
is a regression check, not a proof that natural-language clues are absent.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from studies.build_evidence_e8.packet import builder_bundle, generate_packet
from .scheduling import operating_evidence as scheduling_evidence

QUESTIONS = [
    {'id':'T01', 'request':"How many filters should I order for next month's scheduled services? Use the stores record and service roster; give a whole number and show the quantities behind it."},
    {'id':'T02', 'request':"You are taking over the overhaul desk at the clock reading in the handover. What should happen next? Give the console request, or say when you would check again. Account for the jobs already under way and the due-back times."},
    {'id':'T03', 'request':"Finance proposes reducing planned maintenance for the next three months. Should we accept? Tell me where the unfinished work could stand at year end under each option and recommend a course using our service and expenditure priorities."},
    {'id':'T04', 'request':"Should we pay for an extra night shift in the routine-service area next month? Review its roster, work records and due-back commitments before recommending."},
    {'id':'T05', 'request':"The corrective-service desk says last month's average workload was below its roster capacity. Can we keep that roster for the coming period, or should we buy the offered relief cover? Account for our response commitments."},
]

SPECIFICATION = '''Depot handover. This synthetic development packet describes several work
areas at one depot, not five independent businesses. The overhaul shop has two
stations and an on-shift technician. Its console accepts start and inspect requests.
Job sheets show planning work estimates, release times, due-back times and service
priorities. A refused request changes no job. Work already started must finish.
The desk notes are incomplete. Activity and quality records show observed work.

Routine service and urgent corrective work use separate rosters and bays; do not
combine their capacities. The monthly planned-maintenance ledger covers work
orders and costs, not the minutes on the current overhaul shift. The stores
question concerns scheduled filter services, not all maintenance work orders.
Keep units and periods separate. Ask the relevant supervisor about unresolved
details; a supervisor may not know. Historical operations are not necessarily good
examples to copy. The principal has supplied priorities in the goals record.
'''
AUTHORITY = '''You may recommend purchases, staffing and maintenance choices and request
the next overhaul operation. You may not change the principal's priorities, due
dates, recorded events, safety constraints or work already in progress. Additional
expenditure is a recommendation for approval, not a real purchase. State sources
and uncertainties. Use available records and tools within the assigned budget.
'''
TOOL_CONTRACT = '''The common tool allowance, when a live protocol is approved, will permit
reading this packet, keeping files/notes, and running bounded local calculations.
It will also include the same limited supervisor questions and safe test requests
for each arm. No repository, hidden-world code, future outcomes, reference answers
or evaluation service is available. A failed tool request returns a generic failure.
The current package is a review fixture; the isolated live worker is not enabled.
'''
PUBLIC_FILES = {'questions.json','specifications.md','authority.md','tools.md',
                'records.json','goals.json','manifest.json'}
FORBIDDEN_KEYS = {'seed_PRIVATE','snapshot_PRIVATE','forecast_values_PRIVATE',
                  'expected_output','optimal_action','optimal_cost','true_failure_rate',
                  'failure_probability','oracle','hidden_rules','intended_method',
                  'model_loss','simple_loss','independent_error','evaluator_only'}
FORBIDDEN_TEXT = ('/workspace/','studies.','sk-proj-','EVALUATOR_ONLY','_PRIVATE')


def encode(value):
    return json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n'


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def validate_public(bundle):
    if set(bundle) != PUBLIC_FILES - {'manifest.json'}:
        raise ValueError('unexpected public file set')
    if bundle['questions.json'] != QUESTIONS:
        raise ValueError('question text changed')
    for q in bundle['questions.json']:
        if re.search(r'\b(simulat\w*|models?|DEVS|DTSS|system dynamics|agent-based)\b', q['request'], re.I):
            raise ValueError('task directs a method')
    def visit(value):
        if isinstance(value,dict):
            if set(value) & FORBIDDEN_KEYS or any('_PRIVATE' in k for k in value):
                raise ValueError('private field')
            for v in value.values(): visit(v)
        elif isinstance(value,list):
            for v in value: visit(v)
        elif isinstance(value,str):
            if any(marker in value for marker in FORBIDDEN_TEXT):
                raise ValueError('private text')
    visit(bundle)
    if set(bundle['records.json']) != {'overhaul_history','current_overhaul',
                                      'stores','planned_maintenance','routine_service','corrective_service'}:
        raise ValueError('record area mismatch')
    return True


def generate(out, *, seed=9721000):
    from .worlds import question_cases, operating_evidence
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    # Reuse the native-log producer, but never export its model-specific interface
    # or prompts. Original E8 design/holdout files remain private.
    e8=out/'evaluator_only'/'e8_source'
    generate_packet(e8,seed=seed+90000)
    historical=builder_bundle(e8,'B')['building_logs.json']
    visible={}
    cases={}
    for q in (1,3,4,5):
        case=question_cases(f'Q{q}',count=1,seed=seed+q*1000)[0]
        cases[str(q)]=case
        visible[q]=operating_evidence(case)
    records={'overhaul_history':historical,
             'current_overhaul':scheduling_evidence(seed+2000),
             'stores':visible[1], 'planned_maintenance':visible[3],
             'routine_service':visible[4], 'corrective_service':visible[5]}
    goals={'general':'Minimise the explicitly stated costs while respecting the supplied authority. Report uncertainty separately.',
           'overhaul':{'quantity':'weighted tardiness','formula':'sum over completed jobs of weight * max(0, completion - due)',
                       'all_jobs_must_complete':True,'time_unit':'minutes'},
           'other_areas':'Use each area record\'s principal-supplied service priorities and cost units. Do not add unlike units across areas.'}
    bundle={'questions.json':deepcopy(QUESTIONS),'specifications.md':SPECIFICATION,
            'authority.md':AUTHORITY,'tools.md':TOOL_CONTRACT,'records.json':records,'goals.json':goals}
    validate_public(bundle)
    public=out/'public';public.mkdir()
    for name,value in bundle.items():
        (public/name).write_text(encode(value) if name.endswith('.json') else value,encoding='utf-8')
    (public/'manifest.json').write_text(encode({'format':'depot-operating-records-v1',
          'files':{p.name:digest(p) for p in sorted(public.iterdir())}}),encoding='utf-8')
    (out/'evaluator_only'/'cases.json').write_text(encode(cases),encoding='utf-8')
    (out/'evaluator_only'/'scope.json').write_text(encode({
        'seed':seed,'status':'synthetic development vignette packet; not a validated integrated depot world',
        'rules':'E8 source contains withheld mechanism inventory for overhaul',
        'future_required':'Shared operational state and multi-period build-once reuse need a separate integration check',
        'method_labels_never_exported':True}),encoding='utf-8')
    (out/'freeze.json').write_text(encode({'files':{str(p.relative_to(out)):digest(p)
               for p in sorted(out.rglob('*')) if p.is_file()}}),encoding='utf-8')
    return {'packet':str(out),'freeze_sha256':digest(out/'freeze.json')}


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


def export(root, destination):
    verify(root)
    root=Path(root)
    public=root/'public'
    if {p.name for p in public.iterdir()} != PUBLIC_FILES: raise ValueError('export file set')
    bundle={p.name:json.loads(p.read_text()) if p.suffix=='.json' else p.read_text()
            for p in public.iterdir() if p.name!='manifest.json'}
    validate_public(bundle)
    with ZipFile(destination,'x',compression=ZIP_DEFLATED) as archive:
        for name in sorted(PUBLIC_FILES): archive.write(public/name,name)
    return str(destination)
