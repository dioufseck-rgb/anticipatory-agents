"""Candidate worker shared by native subprocess and sandboxed runtimes."""
import importlib.util,json,sys
from copy import deepcopy
if sys.platform!='win32':
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
from pypdevs.simulator import Simulator
original=Simulator.simulate
counter=0
def measured(self,*args,**kwargs):
    global counter
    counter+=1;self.loglevel=None
    return original(self,*args,**kwargs)
Simulator.simulate=measured
spec=importlib.util.spec_from_file_location('candidate',sys.argv[1]);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
rows=[]
for req in json.load(sys.stdin):
    counter=0;before=deepcopy(req)
    try:
        value=module.advance(req['state'],req['action'],req['until'],req['outcomes'])
        rows.append({'value':value,'error':None,'native_calls':counter,'input_unchanged':req==before})
    except Exception as exc:
        rows.append({'value':None,'error':type(exc).__name__,'native_calls':counter,'input_unchanged':req==before})
print(json.dumps(rows,allow_nan=False))
