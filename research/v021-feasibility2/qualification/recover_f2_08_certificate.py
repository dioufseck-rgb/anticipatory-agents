"""One prospectively authorized replacement for an interrupted read-only check.

The original attempt remains started/unknown forever. This script never retries
its identity or imputes this new result to it. The other nine checks are reused
only as unchanged completed records.
"""
from __future__ import annotations
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SPEC=importlib.util.spec_from_file_location('qualification_certificates',ROOT/'run_certificates.py')
M=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)
TASK=ROOT/'f2_08'
NEW_NAME='q1_reference_suite_2_replacement_1'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    original=TASK/'certificates/q1_reference_suite_2.json'
    old=json.loads(original.read_text())
    if old['state']!='started' or old.get('receipt') is not None:
        raise RuntimeError('Original attempt no longer has the authorized unknown state')
    original_file_hash=digest(original)
    original_outputs=TASK/'certificates/q1_reference_suite_2'
    if list(original_outputs.iterdir()):
        raise RuntimeError('Unexpected original output artifacts require renewed review')
    destination=TASK/'certificates_v2';destination.mkdir(exist_ok=True)
    decision=destination/'recovery_decision.json'
    if not decision.exists():
        M.dump(decision,{'schema':'v021r.certificate_recovery_decision.v1','recorded_before_replacement_dispatch_at':M.utc(),'authority':'Parent coordinator expressly authorized one separately identified read-only replacement after inspecting the interrupted unknown attempt.','reason':'The first certificate batch was externally interrupted before this dispatched reference-suite check had a durable outcome. The retained directory is empty and its journal is still started.','original_attempt':{'path':str(original.relative_to(M.PROJECT)),'file_sha256':original_file_hash,'input_sha256':old['input_sha256'],'retained_outcome':None,'status':'interrupted_unknown_do_not_impute'},'new_attempt_identity':NEW_NAME,'safe_repetition_basis':'The effect executes a reference test suite in a read-only sandbox with private temporary files and no external effects. This is a new certification measurement, not a retry under the old command identity.','other_checks':'All nine completed checks are referenced unchanged and are not rerun.','summary_version':2})
    else:
        saved=json.loads(decision.read_text())
        assert saved['original_attempt']['file_sha256']==original_file_hash
        assert saved['new_attempt_identity']==NEW_NAME
    config=M.SandboxConfig(**old['inputs']['config'])
    runner=old['inputs']['runner']
    for rel,h in runner.items():
        if hashlib.sha256((M.PROJECT/rel).read_bytes()).hexdigest()!=h:
            raise RuntimeError('Execution implementation changed; replacement needs review')
    tree=Path('/workspace/scratch/657bcaf904c9/f2-qualification-runs/f2_08/reference')
    if M.tree_digest(tree)!=old['inputs']['tree_digest']:raise RuntimeError('Reference tree changed')
    path=destination/(NEW_NAME+'.json')
    inputs={**old['inputs'],'name':NEW_NAME}
    input_hash=M.fingerprint(inputs)
    if path.exists():
        record=json.loads(path.read_text())
        if record['input_sha256']!=input_hash or record['state']!='complete':
            raise RuntimeError('Replacement input mismatch or uncertain replacement; no repeated dispatch')
    else:
        record={'schema':'v021r.qualification_run.v1','state':'started','started_at':M.utc(),'input_sha256':input_hash,'inputs':inputs,'recovery_decision_sha256':digest(decision),'satisfies_requirement':'q1_reference_suite_2','does_not_supply_outcome_for_original_attempt':True}
        M.dump(path,record)
        receipt=M.run_pytest(tree,(),config=config,receipt_dir=destination/NEW_NAME)
        record.update(state='complete',completed_at=M.utc(),receipt=receipt,certificate_passed=bool(receipt.get('clean_pass')))
        M.dump(path,record)
    assert digest(original)==original_file_hash,'The original unknown record must stay unchanged'
    completed=[]
    for existing in sorted((TASK/'certificates').glob('q*.json')):
        if existing==original:continue
        saved=json.loads(existing.read_text())
        if saved['state']!='complete' or not saved['certificate_passed']:
            raise RuntimeError('An unchanged prerequisite is not a completed pass')
        completed.append({'name':saved['inputs']['name'],'input_sha256':saved['input_sha256'],'certificate_passed':True,'record_path':str(existing.relative_to(M.PROJECT)),'record_sha256':digest(existing),'reused_unchanged':True})
    assert len(completed)==9
    completed.append({'name':'q1_reference_suite_2','attempt_name':NEW_NAME,'input_sha256':record['input_sha256'],'certificate_passed':record['certificate_passed'],'record_path':str(path.relative_to(M.PROJECT)),'record_sha256':digest(path),'reused_unchanged':False})
    task=json.loads((TASK/'task.json').read_text())
    summary={'schema':'v021r.q1_q6_certificate.v2','task_id':'f2_08','canonical_base':task['canonical_base'],'reference_commit':task['reference_commit'],'completed_checks':10,'required_checks':10,'qualified_Q1_Q6':all(x['certificate_passed'] for x in completed),'records':completed,'superseded_uncertain_attempts':[{'name':'q1_reference_suite_2','record_path':str(original.relative_to(M.PROJECT)),'record_sha256':original_file_hash,'input_sha256':old['input_sha256'],'outcome':'unknown_permanently','new_attempt_is_not_imputed':True}],'recovery_decision_path':str(decision.relative_to(M.PROJECT)),'recovery_decision_sha256':digest(decision),'prior_summary_preserved':str((TASK/'certificates/summary.json').relative_to(M.PROJECT))}
    output=destination/'summary.json'
    if output.exists() and json.loads(output.read_text())!=summary:raise RuntimeError('Refusing to overwrite different completed versioned summary')
    if not output.exists():M.dump(output,summary)
    print(json.dumps({'task_id':'f2_08','summary_version':2,'qualified_Q1_Q6':summary['qualified_Q1_Q6'],'reused_completed_checks':9,'new_attempt':NEW_NAME,'new_attempt_status':record['receipt']['status'],'new_attempt_execution_seconds':record['receipt']['execution_seconds'],'original_attempt_outcome':'unknown_retained_unchanged'},indent=2))

if __name__=='__main__':main()
