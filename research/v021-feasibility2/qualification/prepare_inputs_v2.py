"""Apply the single prospective Q5 input-format restart without changing behavior.

The initial prompts and probes remain intact. Only the repository-root source
layout fact is added uniformly, supported by every canonical Git tree. No
reference function names, source patch or oracle behaviors are added.
"""
from __future__ import annotations
import argparse,copy,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[2]
LAYOUT='Repository paths are relative to its root. Package source is under src/packaging/; tests under tests/.'


def sha(text):return hashlib.sha256(text.encode()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('repository',type=Path);args=p.parse_args()
    old=json.loads((ROOT/'candidate_manifest.json').read_text())
    new=copy.deepcopy(old)
    new['schema']='v021r.feasibility2_candidates.v2'
    new['status']='uniform_layout_input_restart_Q3_Q5_pending_not_study_freeze'
    new['input_revision']={'revision':2,'supersedes_prompt_inputs_only':'candidate_manifest.json','reason':'A prompt-only probe used packaging/_structures.py rather than the required repository-root src/packaging/_structures.py. The frozen parser recorded unresolved; no path repair or negative screening conclusion was imputed.','change':'The same base-layout fact S0 is added to every candidate prompt before all eight Q5 probes are restarted.','exact_added_sentence':LAYOUT,'original_inputs_and_probes_retained':True,'reference_or_oracle_behavior_changed':False,'screening_threshold_or_algorithm_changed':False,'restart_scope':'all eight prompts, including candidates whose first probes were already usable','further_adaptive_format_repair_permitted':False,'authority':'Parent coordinator prospective instruction, before revised Q5 probes.'}
    rows=[]
    for task in new['tasks']:
        original=ROOT/task['task_id']
        destination=ROOT/'inputs_v2'/task['task_id'];destination.mkdir(parents=True,exist_ok=True)
        before=(original/'prompt.txt').read_bytes().decode('utf-8')
        assert sha(before)==task['prompt_sha256']
        anchor='## Original description\n'
        assert before.count(anchor)==1
        after=before.replace(anchor,'## Repository layout\n\nS0. '+LAYOUT+'\n\n'+anchor,1)
        target=destination/'prompt.txt'
        if target.exists() and target.read_bytes().decode('utf-8')!=after:raise RuntimeError('Refusing to overwrite different revised input')
        target.write_text(after)
        trace=json.loads((original/'oracle_trace.json').read_text())
        trace['schema']='v021r.oracle_trace.v2'
        trace['previous_prompt_sha256']=trace['prompt_sha256']
        trace['prompt_sha256']=sha(after)
        trace['prompt_sentences']={'S0':LAYOUT,**trace['prompt_sentences']}
        evidence=subprocess.check_output(['git','ls-tree','-d',task['canonical_base'],'src/packaging','tests'],cwd=args.repository,text=True)
        assert '\tsrc/packaging\n' in evidence and '\ttests\n' in evidence
        trace['base_evidence'].append({'commit':task['canonical_base'],'kind':'base_tree_layout','prompt_sentence':'S0','git_command':['git','ls-tree','-d',task['canonical_base'],'src/packaging','tests'],'output':evidence,'output_sha256':sha(evidence),'description':'Both repository-relative directories exist in the canonical base; this adds no function-level location evidence.'})
        trace['input_revision_note']='Only uniform S0 layout fact added. All scored assertions, their S1+ requirement traces, and oracle hash are unchanged.'
        (destination/'oracle_trace.json').write_text(json.dumps(trace,indent=2)+'\n')
        task['previous_prompt_path']=task['prompt_path']
        task['previous_prompt_sha256']=task['prompt_sha256']
        task['prompt_path']=str(target.relative_to(PROJECT))
        task['prompt_sha256']=sha(after)
        task['oracle_trace_path']=str((destination/'oracle_trace.json').relative_to(PROJECT))
        task['input_revision']=2
        task['qualification']['Q5']='pending_single_uniform_v2_restart_original_probes_preserved'
        task['execution_certificate_reuse']={'basis':'Q1/Q6 depend on the identical canonical base, reference source/tests, scored oracle, planted fixture and execution implementation. Uniform prompt-only S0 layout addition does not alter those executed inputs.','canonical_base_unchanged':True,'reference_commit_unchanged':True,'oracle_sha256_unchanged':True,'Q1_Q6_record_path':str((original/'certificates/summary.json').relative_to(PROJECT)),'completion_is_separate':'Consult certificate summary; this reuse note does not assert that pending executions have completed.'}
        rows.append({'task_id':task['task_id'],'previous_prompt_sha256':task['previous_prompt_sha256'],'prompt_sha256':task['prompt_sha256'],'oracle_sha256':task['oracle_sha256']})
    (ROOT/'candidate_manifest_v2.json').write_text(json.dumps(new,indent=2)+'\n')
    (ROOT/'inputs_v2/revision_record.json').write_text(json.dumps({'schema':'v021r.uniform_layout_input_revision.v1','revision':new['input_revision'],'tasks':rows},indent=2)+'\n')
    print(json.dumps({'revised_prompts':len(rows),'uniform_added_sentence':LAYOUT,'tasks':rows},indent=2))

if __name__=='__main__':main()
