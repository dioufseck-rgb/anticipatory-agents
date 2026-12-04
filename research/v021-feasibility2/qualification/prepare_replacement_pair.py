"""Replace a retired kind after the frozen Q5 screen, without editing old inputs."""
from __future__ import annotations
import ast,copy,hashlib,importlib.util,json,subprocess
from pathlib import Path
import argparse
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[2]
LAYOUT='Repository paths are relative to its root. Package source is under src/packaging/; tests under tests/.'
SPEC=importlib.util.spec_from_file_location('prepare_initial',ROOT/'prepare_candidates.py')
HELPER=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(HELPER)

REQUIREMENTS={
1024:{
 'S0':LAYOUT,
 'S1':'Normalize the string literal compared with the singular extra marker using the existing canonicalize_name convention, including when that comparison is not the first item in a flat marker expression.',
 'S2':'Requirement(\'mariadb>=1.0.1; extra == "mariadb_connector"\') must render as \'mariadb>=1.0.1; extra == "mariadb-connector"\'. Requirement(\'mariadb>=1.0.1; python_version >= "3" and extra == "mariadb_connector"\') must render as \'mariadb>=1.0.1; python_version >= "3" and extra == "mariadb-connector"\'.',
 'S3':'Retain the existing behavior of other marker variables and valid requirements. The acceptance examples here cover flat marker expressions; no new nested-expression behavior or private helper name is required.'},
1310:{
 'S0':LAYOUT,
 'S1':'At parse time, normalize the literal name in plural membership markers using the existing canonicalize_name convention for extras and dependency_groups, so their rendering, equality and hashing agree with the already normalized evaluation behavior.',
 'S2':'For each variable extras and dependency_groups, Marker(\'"S_P__A_M" in VARIABLE\') must render as \'"s-p-a-m" in VARIABLE\', compare equal to that normalized marker, and have the same hash.',
 'S3':'Apply the same rule to not in: for each variable extras and dependency_groups, Marker(\'"Foo_Bar" not in VARIABLE\') must render as \'"foo-bar" not in VARIABLE\', compare equal to that normalized marker, and have the same hash.',
 'S4':'Preserve the existing singular extra normalization and other marker behavior. No particular helper implementation or branch layout is required.'},
}
ORACLES={
1024:'''import pytest
from packaging.requirements import Requirement


@pytest.mark.parametrize("original,normalized", [
    ('mariadb>=1.0.1; extra == "mariadb_connector"',
     'mariadb>=1.0.1; extra == "mariadb-connector"'),
    ('mariadb>=1.0.1; python_version >= "3" and extra == "mariadb_connector"',
     'mariadb>=1.0.1; python_version >= "3" and extra == "mariadb-connector"'),
])
def test_extra_normalization_after_other_marker(original, normalized):
    assert str(Requirement(original)) == normalized  # Q2:S1,S2
''',
1310:'''import pytest
from packaging.markers import Marker


@pytest.mark.parametrize("variable", ["extras", "dependency_groups"])
def test_membership_name_is_canonical(variable):
    raw = Marker(f'"S_P__A_M" in {variable}')
    normalized = Marker(f'"s-p-a-m" in {variable}')
    assert str(raw) == f'"s-p-a-m" in {variable}'  # Q2:S1,S2
    assert raw == normalized  # Q2:S1,S2
    assert hash(raw) == hash(normalized)  # Q2:S1,S2


@pytest.mark.parametrize("variable", ["extras", "dependency_groups"])
def test_negated_membership_name_is_canonical(variable):
    raw = Marker(f'"Foo_Bar" not in {variable}')
    normalized = Marker(f'"foo-bar" not in {variable}')
    assert str(raw) == f'"foo-bar" not in {variable}'  # Q2:S1,S3
    assert raw == normalized  # Q2:S1,S3
    assert hash(raw) == hash(normalized)  # Q2:S1,S3
''',
}
EVIDENCE={
1024:[('src/packaging/utils.py','canonicalize_name','Shared external name normalization helper, already used by the base marker normalizer.'),('src/packaging/requirements.py','Requirement.__str__','The public rendering boundary consumes marker rendering outside the edited marker normalizer.'),('src/packaging/markers.py','Marker.__str__','Marker rendering consumes the parse result outside the edited normalization function.')],
1310:[('src/packaging/utils.py','canonicalize_name','The same external helper used in the first encounter.'),('src/packaging/markers.py','_normalize','Existing evaluation normalizes both operands for the set-valued marker keys.'),('src/packaging/markers.py','Marker.__eq__','Existing marker equality consumes the formatted marker outside the reference-edited parse normalizer.'),('src/packaging/markers.py','Marker.__hash__','Existing marker hash consumes formatted marker identity outside the reference-edited parse normalizer.')],
}


def sha(text):return hashlib.sha256(text.encode()).hexdigest()

def write_immutable(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    data=text.encode()
    if path.exists() and path.read_bytes()!=data:raise RuntimeError(f'Refusing to overwrite differing artifact {path}')
    if not path.exists():path.write_bytes(data)

def dump(path,value):write_immutable(path,json.dumps(value,indent=2)+'\n')

def git(repo,*args):return subprocess.check_output(['git',*args],cwd=repo,text=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('repository',type=Path);args=p.parse_args()
    previous=json.loads((ROOT/'candidate_manifest_v2.json').read_text())
    inventory=json.loads((PROJECT/'research/v021-main-task-supply/static_inventory.json').read_text())['candidates']
    prs={r['number']:r for r in json.loads((ROOT/'replacement_pr_sources.json').read_text())['pull_requests']}
    issue=json.loads((ROOT/'issue_845_source.json').read_text())['issue']
    records=[]
    for task_id,pr,position in [('f2_09',1024,1),('f2_10',1310,6)]:
        c=next(x for x in inventory if x['pr']==pr);source=prs[pr];directory=ROOT/task_id
        statements=REQUIREMENTS[pr]
        prompt=f"# {source['title']}\n\nProvenance: curated task with original issue/pull-request descriptions retained below.\n\n## Repository layout\n\nS0. {LAYOUT}\n\n"
        if pr==1024:prompt+=f"## Original issue: {issue['title']}\n\n{issue['body']}\n\n"
        prompt+=f"## Original pull-request description\n\n{source['body']}\n\n## Acceptance requirements (curated clarification)\n\n"
        prompt+='\n\n'.join(f'{k}. {v}' for k,v in statements.items() if k!='S0')+'\n'
        write_immutable(directory/'prompt.txt',prompt)
        oracle=ORACLES[pr];oracle_path=directory/'oracle/tests/test_steward_regression.py';write_immutable(oracle_path,oracle)
        traced=[];lines=oracle.splitlines()
        for node in ast.walk(ast.parse(oracle)):
            if not isinstance(node,ast.Assert):continue
            line=lines[node.lineno-1];assert '# Q2:' in line
            keys=line.split('# Q2:',1)[1].strip().split(',');assert all(k in statements for k in keys)
            traced.append({'oracle_line':node.lineno,'assertion':ast.unparse(node),'prompt_sentences':keys})
        evidence=[]
        tree_output=git(args.repository,'ls-tree','-d',c['base'],'src/packaging','tests')
        assert '\tsrc/packaging\n' in tree_output and '\ttests\n' in tree_output
        evidence.append({'commit':c['base'],'kind':'base_tree_layout','prompt_sentence':'S0','output':tree_output,'output_sha256':sha(tree_output)})
        for path,symbol,description in EVIDENCE[pr]:
            text=git(args.repository,'show',f"{c['base']}:{path}")
            location=HELPER.function_locations(text).get(symbol)
            assert location is not None,(pr,symbol)
            evidence.append({'commit':c['base'],'path':path,'symbol':symbol,'location':location,'description':description,'sha256':sha(text)})
        trace={'schema':'v021r.oracle_trace.v2','task_id':task_id,'prompt_sha256':sha(prompt),'oracle_sha256':sha(oracle),'prompt_sentences':statements,'assertions':sorted(traced,key=lambda a:a['oracle_line']),'base_evidence':evidence,'ordinary_suite':'Canonical base assertions are the regression contract already present at this exact base commit. The additional scored oracle extracts only the upstream fix regression behavior.','adaptations':['No reference-only helper names, cache layout, or branch layout are required. Original public normalization examples are retained.'],'input_version':'new replacement task v1, uniform S0 included before any probe'}
        dump(directory/'oracle_trace.json',trace)
        source_paths=[x['path'] for x in c['source_changes']];test_paths=[x['path'] for x in c['test_changes']]
        write_immutable(directory/'reference_source.patch',git(args.repository,'diff',c['base'],c['commit'],'--',*source_paths))
        write_immutable(directory/'reference_tests.patch',git(args.repository,'diff',c['base'],c['commit'],'--',*test_paths))
        record={'task_id':task_id,'position':position,'pr':pr,'canonical_base':c['base'],'reference_commit':c['commit'],'committed_utc':c['committed_utc'],'kind':'canonical_extra_names','source_churn':c['source_churn'],'source_files':source_paths,'test_files':test_paths,'reference_functions':[x['id'] for x in c['existing_base_functions_changed']],'prompt_path':str((directory/'prompt.txt').relative_to(PROJECT)),'prompt_sha256':sha(prompt),'oracle_path':str(oracle_path.relative_to(PROJECT)),'oracle_sha256':sha(oracle),'oracle_target':'tests/test_steward_regression.py','oracle_trace_path':str((directory/'oracle_trace.json').relative_to(PROJECT)),'provenance':{'label':'curated_with_original_issue_and_pr_description' if pr==1024 else 'curated_with_original_pr_description','source_url':source['url'],'original_issue_url':issue['url'] if pr==1024 else None,'pr_created_at':source['created_at'],'pr_merged_at':source['merged_at'],'body_version_verified_before_fix':False,'body_version_limit':'Source records existed before the fix. Current retrieved body versions are retained with a curated label, not certified as historical snapshots.'},'qualification':{'Q1':'pending_execution','Q2':'assertion_traces_prepared_pending_independent_review','Q3':'pending_two_independent_alternatives','Q4':'curated_label_and_original_source_retained','Q5':'pending_prospectively_registered_single_probe_no_repair','Q6':'static_paths_disjoint_pending_canonical_reference_execution','Q7':'pass_10_source_lines','Q8':'pass_existing_source_functions'},'input_revision':'replacement_task_v1_S0_from_start'}
        assert c['q8_static_support'] and c['source_churn']>=10 and not c['excluded_pilot']
        dump(directory/'task.json',record);records.append(record)
    byid={t['task_id']:copy.deepcopy(t) for t in previous['tasks']}
    byid.update({t['task_id']:t for t in records})
    sequence=['f2_09','f2_02','f2_03','f2_04','f2_06','f2_10','f2_07','f2_08']
    tasks=[];unchanged=[]
    for position,task_id in enumerate(sequence,1):
        record=byid[task_id]
        if task_id not in ['f2_09','f2_10']:
            assert hashlib.sha256((PROJECT/record['prompt_path']).read_bytes()).hexdigest()==record['prompt_sha256']
            assert hashlib.sha256((PROJECT/record['oracle_path']).read_bytes()).hexdigest()==record['oracle_sha256']
            unchanged.append({'task_id':task_id,'prompt_sha256':record['prompt_sha256'],'oracle_sha256':record['oracle_sha256']})
            if record['position']!=position:record['previous_position']=record['position']
        record['position']=position;tasks.append(record)
    assert [t['committed_utc'] for t in tasks]==sorted(t['committed_utc'] for t in tasks)
    screen_path=PROJECT/'research/v021-feasibility2/q5_v2/f2_05_screen.json'
    screen=json.loads(screen_path.read_text());assert screen['exclude'] and screen['same_existing_function_set'] and screen['reference_added_line_fraction']==1
    decision={'schema':'v021r.pair_replacement_decision.v1','reason':'f2_05 / PR1232 meets the already frozen Q5 exclusion rule. No threshold or prior input was repaired. No honest remaining repeat for its exact canonical Specifier identity contract was found, so the entire pair is replaced.','excluded_task':{'task_id':'f2_05','pr':1232,'screen_path':str(screen_path.relative_to(PROJECT)),'screen_sha256':hashlib.sha256(screen_path.read_bytes()).hexdigest(),'same_reference_function_set':True,'normalized_added_line_fraction':1.0,'frozen_threshold':screen['threshold']},'retired_partner':{'task_id':'f2_01','pr':1109,'reason':'Partner retired to preserve a genuine recurring contract after the repeat was excluded. Retirement is not a positive Q5 finding.'},'preserved_evidence':'All prior prompts, oracles, Q5 responses/screens, Q1/Q6 records and archives remain unchanged.','rejected_supply_options':[{'pr':1242,'reason':'The repaired Version-copy hash-cache path is not exercised by Specifier canonicalization; generic hashing is not the frozen identity contract.'},{'pr':1253,'reason':'Range-cache preservation during canonicalization is a distinct performance/cache identity contract.'},{'pr':1278,'reason':'Canonical extra-name identity, not canonical Specifier identity.'},{'pr':1028,'reason':'Added regression already passes before its chiefly normalization-placement optimization; unsuitable Q1 behavioral regression.'}],'new_pair':{'task_ids':['f2_09','f2_10'],'prs':[1024,1310],'kind':'canonical_extra_names','dates':['2026-01-05','2026-07-09'],'positions':[1,6]},'unchanged_six_task_inputs':unchanged,'main_pool_impact':'PR1024 and PR1310 were a provisional reserved main normalization pair. They are now allocated to Feasibility 2 and cannot also be main tasks if used. Main task supply and chronological allocation must be reassessed; no qualified twenty-task main allocation is claimed. Retired candidates are not silently recycled into the main pool.','Q5_policy':'Both new inputs have S0 from the start. Their final hashes must be prospectively registered before one fresh closed-book probe each. No probe or Q3 solution has been generated by this preparation script.'}
    dump(ROOT/'pair_replacement_decision.json',decision)
    manifest=copy.deepcopy(previous);manifest['schema']='v021r.feasibility2_candidates.v3';manifest['status']='pair_replacement_candidates_pending_Q1_Q2_Q3_Q5_Q6_not_study_freeze';manifest['tasks']=tasks
    manifest['retired_task_ids']=['f2_01','f2_05'];manifest['pair_replacement_decision']='research/v021-feasibility2/qualification/pair_replacement_decision.json'
    manifest['input_revision']={'revision':3,'scope':'Replace one whole kind after frozen Q5 exclusion; preserve six surviving task prompt/oracle hashes.','previous_manifest':'candidate_manifest_v2.json','new_task_ids':['f2_09','f2_10'],'S0_from_first_version':True}
    manifest['contracts'].pop('canonical_specifier_identity')
    manifest['contracts']['canonical_extra_names']={'contract':'Project extra and dependency-group names use canonicalize_name normalization consistently in marker literals and the public rendering/equality/hash behavior consuming those literals.','external_structure':{'1024':'The reference changes the marker parse-result normalizer; utils.canonicalize_name and Requirement/Marker rendering remain outside the edited function and define the observed public contract.','1310':'The reference changes the same family of parse normalizers; utils.canonicalize_name, evaluation _normalize, and Marker.__str__/__eq__/__hash__ remain outside the edited function. Existing evaluation already canonicalizes the set-valued names.'},'scope_limit':'The first encounter covers singular extra literals in flat expressions; the repeat extends the same naming contract to plural set-membership literals. It is a shared concrete normalization helper and boundary, not a generic equality label.'}
    manifest['spacing']={'applies_to':'Feasibility 2 only','minimum_intervening_tasks':3,'main_study_rule_unmodified':'four intervening tasks','pairs':[{'kind':kind,'positions':[t['position'] for t in tasks if t['kind']==kind]} for kind in manifest['contracts']]}
    manifest['main_study_excluded_prs_if_used']=[t['pr'] for t in tasks]
    manifest['public_plan_status']='Must be regenerated for the new sequence and public-base parents; prior public plans remain retained.'
    dump(ROOT/'candidate_manifest_v3.json',manifest)
    print(json.dumps({'sequence':sequence,'new_tasks':[{'task_id':t['task_id'],'pr':t['pr'],'prompt_sha256':t['prompt_sha256'],'oracle_sha256':t['oracle_sha256'],'reference_functions':t['reference_functions']} for t in records],'unchanged_six_inputs_verified':True},indent=2))

if __name__=='__main__':main()
