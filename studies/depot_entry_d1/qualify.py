"""Offline D1 fixture qualification: no provider, API key or live option.

Run once into a new directory. All thresholds, seed partitions and source bytes
are sealed before evaluating cases. Historical threshold diagnostics remain in
the report, but effect size does not block progression (25 December amendment).
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import mean
from time import perf_counter

from .packet import encode, digest, generate, export, verify
from .scheduling import evaluate_scheduling

SEED = 9721000
CASES = 12
RELATIVE_GAIN = .05
TOLERANCE = 1e-8
PROGRESSION_POLICY = {
    'amended_on': '2026-12-25',
    'effect_size_gate_required': False,
    'relative_gain_role': 'descriptive historical benchmark only',
    'paid_execution_authorized': False,
}


def source_files():
    base=Path(__file__).resolve().parents[2]
    files=list(Path(__file__).parent.glob('*.py'))
    for directory in ('studies/workshop_b2','studies/workshop_b2_use','studies/build_evidence_e8','studies/experiment_design_ed1'):
        files += list((base/directory).glob('*.py'))
    files += [base/'docs/MODELING_CONSTITUTION_V1.md',base/'docs/DEPOT_ENTRY_D1_PROTOCOL.md']
    return {str(p.relative_to(base)):digest(p) for p in sorted(set(files))}


def run(out):
    from .worlds import question_cases, evaluate_case
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    constitution=(Path(__file__).resolve().parents[2]/'docs/MODELING_CONSTITUTION_V1.md').read_text()
    constitution=constitution.split('```markdown\n',1)[1].split('```',1)[0]
    freeze={'kind':'development screen, not preregistered live inference',
        'seed':SEED,'count_per_question':CASES,'sources':source_files(),
        'constitution_text_sha256':sha256(constitution.encode()).hexdigest(),
        'thresholds':{'q2_q3_q5_relative_loss_gain':RELATIVE_GAIN,
                      'q1_q4_max_absolute_loss_difference':TOLERANCE},
        'runtime':{'python':platform.python_version()},'api_calls_authorized':0}
    freeze['progression_policy']=dict(PROGRESSION_POLICY)
    (out/'pre_run_freeze.json').write_text(encode(freeze))
    packet=generate(out/'packet',seed=SEED)
    export(out/'packet',out/'Depot_D1_Example_Packet.zip')
    rows=[]
    for q in range(1,6):
        cases=range(CASES) if q==2 else question_cases(f'Q{q}',count=CASES,seed=SEED+q*1000)
        for i,case in enumerate(cases):
            started=perf_counter()
            row=evaluate_scheduling(SEED+q*1000+i) if q==2 else evaluate_case(case)
            if q!=2:
                row['simple_loss']=row['simple_cost'];row['model_loss']=row['model_cost']
                row['simple']=row['details']['simple_rule']
                row['reference']='Supplied stock-flow/DEVS calculation; independent arithmetic or calendar gives the same values'
            row['elapsed_seconds_qualification']=perf_counter()-started
            row['question']=q;row['index']=i
            rows.append(row)
            with (out/'cases_PRIVATE.jsonl').open('a') as journal:
                journal.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n')
        print('completed question',q,'cases',len(cases),flush=True)
    summary={}
    for q in range(1,6):
        subset=[r for r in rows if r['question']==q]
        simple=mean(r['simple_loss'] for r in subset)
        model=mean(r['model_loss'] for r in subset)
        delta=simple-model
        relative=delta/simple if simple>0 else None
        checks=max(r['independent_error'] for r in subset)
        passes=(relative is not None and relative>=RELATIVE_GAIN) if q in (2,3,5) else all(
            abs(r['simple_loss']-r['model_loss'])<=TOLERANCE for r in subset)
        summary[str(q)]={'cases':len(subset),'simple_mean_loss':simple,
             'reference_mean_loss':model,'mean_loss_reduction':delta,
             'relative_loss_reduction':relative,'max_independent_error':checks,
             'better':sum(r['model_loss']<r['simple_loss']-TOLERANCE for r in subset),
             'tied':sum(abs(r['model_loss']-r['simple_loss'])<=TOLERANCE for r in subset),
             'worse':sum(r['model_loss']>r['simple_loss']+TOLERANCE for r in subset),
             'numeric_gate_pass':passes,'independent_check_pass':checks<=TOLERANCE and all(r.get('trace_mismatches',0)==0 for r in subset),
             'simple':subset[0].get('simple','see case records'),
             'reference':subset[0].get('reference','see case records'),
             'scope':subset[0].get('scope','supplied diagnostic computation'),
             'simple_cpu_seconds':sum(r.get('simple_cpu_seconds',0.) for r in subset) if q!=2 else None,
             'model_cpu_seconds':sum(r.get('model_cpu_seconds',0.) for r in subset) if q!=2 else None,
             'native_transition_checks':sum(r.get('native_transition_checks',0) for r in subset),
             'trace_mismatches':sum(r.get('trace_mismatches',0) for r in subset),
             'qualification_elapsed_seconds':sum(r['elapsed_seconds_qualification'] for r in subset)}
    controls=[]
    # Counterexamples are retained outside the primary gates, not substituted for
    # an unfavorable designated case. These show where the mechanisms stop paying.
    from .worlds import negative_control
    for q in ('Q3','Q5'):
        case=negative_control(question_cases(q,count=1,seed=SEED+int(q[1:])*1000)[0])
        controls.append(evaluate_case(case))
    (out/'controls_PRIVATE.json').write_text(encode(controls))
    checks={'sources_unchanged':source_files()==freeze['sources'],
            'packet_unchanged':verify(out/'packet'),
            'numerical_gate_pass':all(r['numeric_gate_pass'] for r in summary.values()),
            'independent_checks_pass':all(r['independent_check_pass'] for r in summary.values()),
            'integrated_depot_gate_pass':False,'live_execution_gate_pass':False}
    result={'status':'offline development fixture results; not agent performance',
        'api_calls':0,'live_build_claim':False,'questions':summary,'checks':checks,
        'packet_freeze_sha256':packet['freeze_sha256'],
        'pre_run_freeze_sha256':digest(out/'pre_run_freeze.json'),
        'controls':controls,'stop':'Protocol review required; no paid execution path provided'}
    result['progression_policy']=dict(PROGRESSION_POLICY)
    (out/'summary.json').write_text(encode(result))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    result=run(args.out)
    print(json.dumps(result['checks'],sort_keys=True))
