"""Offline runtime qualification. Never creates an API client or spends tokens."""
import argparse,json,os,tempfile
from pathlib import Path
from .runtime import resolve,DEFAULT_IMAGE
from .candidate import assess_file
from .validation import public_cases,hidden_cases


def qualify(runtime):
    reference=Path(__file__).with_name('reference.py')
    results={}
    for label,cases in [('public',public_cases()),('hidden',hidden_cases())]:
        assessment=assess_file(reference,cases,runtime=runtime)
        results[label]={'pass':assessment['pass'],'checks':len(assessment['checks'])}
        if not assessment['pass']:raise RuntimeError(f'{label} reference qualification failed: {assessment}')
    # Check environment filtering in every runtime, isolation only where provided.
    with tempfile.TemporaryDirectory(prefix='b2 preflight, ') as folder:
        source=Path(folder)/'probe.py'
        source.write_text('''import os,socket
def advance(state,action,until,outcomes):
    assert 'B2_PREFLIGHT_CANARY' not in os.environ
    assert 'OPENAI_API_KEY' not in os.environ
    if not state['sandboxed']:return {'environment_filtered':True}
    paths=['/candidate/model.py','/app/worker.py','/usr/forbidden-write']
    if state['read_only_root']:paths.append('/forbidden-write')
    for path in paths:
        try:
            with open(path,'a') as stream:stream.write('forbidden')
        except OSError:pass
        else:raise AssertionError('writable source or root')
    try:
        connection=socket.create_connection(('192.0.2.1',443),timeout=0.5)
    except OSError:pass
    else:
        connection.close();raise AssertionError('outbound network available')
    return {'environment_filtered':True}
''',encoding='utf-8')
        old=os.environ.get('B2_PREFLIGHT_CANARY')
        os.environ['B2_PREFLIGHT_CANARY']='must-not-reach-candidate'
        try:
            result=runtime.run(source,[dict(state={'read_only_root':runtime.backend=='docker',
                'sandboxed':runtime.backend!='native'},action=None,until=0,outcomes={})])
        finally:
            if old is None:os.environ.pop('B2_PREFLIGHT_CANARY',None)
            else:os.environ['B2_PREFLIGHT_CANARY']=old
        if result.returncode:raise RuntimeError('Runtime probe worker failed')
        rows=json.loads(result.stdout)
        if len(rows)!=1 or rows[0]['error'] or rows[0]['value']!={'environment_filtered':True}:
            raise RuntimeError('Runtime boundary check failed')
        results['environment_filter']={'pass':True}
        results['isolation']=({'status':'not_provided','note':'Native code has host user filesystem and network permissions.'}
                              if runtime.backend=='native' else {'pass':True})
    return dict(backend=runtime.backend,runtime=runtime.identifier,results=results,api_calls=0)


def main():
    p=argparse.ArgumentParser();p.add_argument('--runtime',choices=['auto','native','bwrap','docker'],default='auto')
    p.add_argument('--image',default=DEFAULT_IMAGE);args=p.parse_args()
    print(json.dumps(qualify(resolve(args.runtime,args.image)),indent=2))


if __name__=='__main__':main()
