"""Explicit live construction entry point; no implicit paid execution."""
from pathlib import Path
import argparse,hashlib,json,os,time,importlib.metadata
from studies.model_build.provider import Provider, ProviderInfrastructureStop
from .runtime import resolve,DEFAULT_IMAGE
from .candidate import assess_file
from .validation import public_cases,hidden_cases
from .oracle import advance


def save(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--stop-on-provider-error',action='store_true',help='Stop the whole collection after a recorded provider failure')
    p.add_argument('--stream',action='store_true',help='Stream response events while retaining only final source and transport timings')
    p.add_argument('--runtime',choices=['auto','native','bwrap','docker'],default='auto')
    p.add_argument('--image',default=DEFAULT_IMAGE)
    p.add_argument('--prompt-key',action='store_true',help='Prompt privately if OPENAI_API_KEY is not already set')
    args=p.parse_args()
    here=Path(__file__).parent;root=here.parents[1]
    runtime=resolve(args.runtime,args.image)
    if runtime.backend=='native':print('Native mode: generated Python runs with your user permissions; no filesystem/network sandbox.',flush=True)
    if not assess_file(here/'reference.py',public_cases(),runtime=runtime)['pass']:raise SystemExit('Runtime preflight failed; no API calls made.')
    if args.output.exists():raise SystemExit('Output already exists; choose a new directory to preserve prior runs.')
    if args.prompt_key and not os.environ.get('OPENAI_API_KEY'):
        import getpass,warnings
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            key=getpass.getpass('OpenAI API key (hidden; this process only): ').strip()
        if key:os.environ['OPENAI_API_KEY']=key
    if not os.environ.get('OPENAI_API_KEY'):raise SystemExit('Configure OPENAI_API_KEY privately or use --prompt-key.')
    config=json.loads((root/'experiments/model_build_b1.json').read_text(encoding='utf-8'))
    config.update(builder_output_tokens=32768,api_timeout_seconds=900,
                  max_api_calls=9,replicates=3,max_build_attempts=3,hidden_seed=482103,
                  stop_on_provider_error=args.stop_on_provider_error,transport='stream' if args.stream else 'nonstream',
                  execution_backend=runtime.backend,candidate_sandboxed=runtime.backend!='native')
    out=args.output;out.mkdir(parents=True,exist_ok=False)
    files=list(here.glob('*.py'))+list(here.glob('*.md'))+[here/'Dockerfile',here/'Dockerfile.dockerignore',
          root/'studies/model_build/provider.py',root/'studies/model_build/isolation.py',
          root/'studies/model_build/requirements.txt',root/'studies/model_build/vendor/pypdevs-2.4.2-py3-none-any.whl']
    manifest={}
    for f in files:
        name=f.relative_to(root).as_posix();dst=out/'frozen_source'/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(f.read_bytes())
        manifest[name]=hashlib.sha256(f.read_bytes()).hexdigest()
    save(out/'freeze.json',{'config':config,'files':manifest,'runtime':runtime.identifier,
         'pythonpdevs':importlib.metadata.version('pypdevs'),'openai':importlib.metadata.version('openai'),
         'scope':'build and behavioral admission only; source review pending'})
    examples=[]
    for name,s,a,t,o,reject in public_cases():
        examples.append(dict(name=name,state=s,action=a,until=t,outcomes=o,expected='ValueError' if reject else advance(s,a,t,o)))
    save(out/'status.json',{'status':'running'})
    try:
        if args.stream:
            from openai import OpenAI
            from .transport import StreamingClient
            client=StreamingClient(OpenAI(timeout=config['api_timeout_seconds'],max_retries=0),out)
            provider=Provider(out,config,client=client)
        else:provider=Provider(out,config)
        for rep in range(3):
            folder=out/f'rep-{rep}';folder.mkdir();started=time.perf_counter()
            messages=[{'role':'system','content':(here/'public_contract.md').read_text(encoding='utf-8')},
                      {'role':'user','content':json.dumps({'public_checks':examples,'task':'Build the predictor; return source JSON.'})}]
            admitted=None
            for attempt in range(3):
                value,meter=provider.ask(f'rep-{rep}/build/{attempt}',messages,'build')
                assessment={'pass':False,'error':'invalid_source'}
                if isinstance(value,dict) and set(value)=={'source'} and isinstance(value['source'],str) and 0<len(value['source'])<=100000:
                    source=folder/f'attempt-{attempt}.py';source.write_text(value['source'],encoding='utf-8',newline='\n')
                    try:assessment=assess_file(source,public_cases(),runtime=runtime)
                    except Exception as exc:assessment={'pass':False,'error':type(exc).__name__}
                save(folder/f'attempt-{attempt}.json',{'meter':meter,'assessment':assessment})
                if assessment['pass']:admitted=source;break
                if meter['event']=='provider_failure':break
                messages.extend([{'role':'assistant','content':json.dumps(value)},
                                 {'role':'user','content':json.dumps({'public_feedback':assessment,'task':'Revise; return source JSON.'})}])
            save(folder/'frozen_model.json',{'behaviorally_admitted':admitted is not None,'source':admitted.name if admitted else None,
                 'sha256':hashlib.sha256(admitted.read_bytes()).hexdigest() if admitted else None,
                 'construction_seconds':time.perf_counter()-started,'mechanistic_admission':'pending_source_review'})
            if admitted:
                digest=hashlib.sha256(admitted.read_bytes()).hexdigest()
                save(folder/'hidden.json',assess_file(admitted,hidden_cases(seed=config['hidden_seed']+10000*rep),runtime=runtime))
                if hashlib.sha256(admitted.read_bytes()).hexdigest()!=digest:raise RuntimeError('Frozen source changed')
            if args.stop_on_provider_error and meter['event']=='provider_failure':
                raise ProviderInfrastructureStop('Provider failure recorded; collection stopped without another request')
        save(out/'status.json',{'status':'collection_complete','source_review':'required_before_mechanistic_claims'})
    except BaseException as exc:
        save(out/'status.json',{'status':'incomplete','error':type(exc).__name__});raise


if __name__=='__main__':main()
