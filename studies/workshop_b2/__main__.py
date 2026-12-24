"""Offline qualification only; never calls an LLM."""
import argparse,json,hashlib
from pathlib import Path
from . import reference, validation
from .spec import fixture
from .tree import explore


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    public=validation.assess(reference.advance,validation.public_cases())
    hidden=validation.assess(reference.advance,validation.hidden_cases())
    mutants={n:validation.assess(validation.mutant(n),validation.public_cases()) for n in validation.MUTANTS}
    state=reference.advance(fixture(),('start',0,'A'),5,{})
    tree=explore(reference.advance,state,depth=3,budget=100)
    sources={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in Path(__file__).parent.glob('*.py')}
    summary={'status':'engineering_only','live_llm_calls':0,'public':public,'held_out':hidden,
             'mutants':mutants,'sources':sources,'tree_nodes':len(tree['nodes']),'tree_queries':tree['model_queries'],
             'note':'Generated diagnostics are known to benchmark authors; not a blind LLM build evaluation.'}
    (args.output/'qualification.json').write_text(json.dumps(summary,indent=2)+'\n')
    (args.output/'tree.json').write_text(json.dumps(tree,indent=2)+'\n')
    assert public['pass'] and hidden['pass'] and all(not r['pass'] for r in mutants.values())
    print(json.dumps({'public_checks':len(public['checks']),'held_out_checks':len(hidden['checks']),
                      'mutants_rejected':len(mutants),'tree_nodes':len(tree['nodes']),'live_llm_calls':0}))


if __name__=='__main__':main()
