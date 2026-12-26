"""Functional OS-isolation checks using harmless local canaries only."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.depot0.sandbox import CodeSession, Limits, preflight


class Depot0WorkerTests(unittest.TestCase):
    def test_preflight_positive_computation_and_boundary_checks(self):
        result=preflight()
        self.assertTrue(result['passed'],result)
        self.assertTrue(result['checks']['network_denied'])

    def test_python_standard_library_and_readonly_packet(self):
        worker=CodeSession({'work':[2,3,4]})
        result=worker.run("import json, statistics, heapq, math, random\nx=json.load(open('packet.json')); print(statistics.mean(x['work']))")
        self.assertEqual(result['status'],'ok',result)
        self.assertEqual(result['stdout'],'3\n')
        result=worker.run("open('packet.json','w').write('changed')")
        self.assertEqual(result['status'],'error')
        self.assertEqual(worker.run("import json; print(json.load(open('packet.json'))['work'])")['stdout'],'[2, 3, 4]\n')

    def test_host_file_and_environment_canaries_are_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            canary=Path(directory)/'harmless_canary.txt';canary.write_text('outside-value')
            source=f"import os, pathlib; print(pathlib.Path({str(canary)!r}).exists()); print('DEPOT0_HOST_CANARY' in os.environ)"
            with patch.dict(os.environ,{'DEPOT0_HOST_CANARY':'outside-value'}):
                result=CodeSession({}).run(source)
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['stdout'],'False\nFalse\n')

    def test_files_persist_within_session_but_not_between_sessions(self):
        with CodeSession({}) as first:
            result=first.run("open('calculation.py','w').write('answer=17\\n')")
            self.assertEqual(result['artifacts'][0]['text'],'answer=17\n')
            self.assertEqual(first.run('import calculation;print(calculation.answer)')['stdout'],'17\n')
            other=CodeSession({}).run("import pathlib; print(pathlib.Path('calculation.py').exists())")
            self.assertEqual(other['stdout'],'False\n')
        self.assertEqual(first.files,{})

    def test_raw_socket_syscall_and_process_creation_are_denied(self):
        source='''import ctypes, os, json
libc=ctypes.CDLL(None,use_errno=True)
checks={}
checks['raw_socket_denied']=libc.syscall(41,2,1,0)==-1 and ctypes.get_errno()==1
try:
    child=os.fork()
    if child==0: os._exit(1)
    checks['fork_denied']=False
except OSError: checks['fork_denied']=True
try:
    os.execv('/usr/bin/python3.13',['python3.13','-c','print(99)'])
    checks['exec_denied']=False
except OSError: checks['exec_denied']=True
print(json.dumps(checks))
'''
        result=CodeSession({}).run(source)
        self.assertEqual(result['status'],'ok',result)
        self.assertTrue(all(json.loads(result['stdout']).values()))

    def test_resource_hard_limits_cannot_be_raised(self):
        source='''import resource,json
checks={}
for name in ['RLIMIT_CPU','RLIMIT_AS','RLIMIT_FSIZE','RLIMIT_NOFILE']:
    limit=getattr(resource,name)
    old=resource.getrlimit(limit)
    try:
        resource.setrlimit(limit,(old[1]+1,old[1]+1))
        checks[name]=False
    except (ValueError,OSError): checks[name]=True
print(json.dumps(checks))
'''
        result=CodeSession({}).run(source)
        self.assertEqual(result['status'],'ok',result)
        self.assertTrue(all(json.loads(result['stdout']).values()))

    def test_wall_limit_stops_sleeping_code(self):
        result=CodeSession({},Limits(wall_seconds=.3)).run('import time; time.sleep(5)')
        self.assertEqual(result['status'],'timeout')
        self.assertLess(result['elapsed_seconds'],2.)

    def test_cpu_limit_stops_busy_code(self):
        result=CodeSession({},Limits(cpu_seconds=1,wall_seconds=4)).run('while True: pass')
        self.assertIn(result['status'],('resource_limit','error'))
        self.assertLess(result['elapsed_seconds'],3.)

    def test_memory_limit_blocks_large_allocation(self):
        result=CodeSession({},Limits(memory_bytes=64*1024*1024)).run("x=bytearray(128*1024*1024)")
        self.assertEqual(result['status'],'error',result)
        self.assertIn('MemoryError',result['stderr'])

    def test_raw_output_is_bounded_by_host_monitor(self):
        result=CodeSession({}).run("import os; os.write(1,b'x'*(1024*1024))")
        self.assertEqual(result['status'],'output_limit')
        self.assertEqual(result['stdout'],'')

    def test_file_size_and_artifact_count_are_bounded(self):
        worker=CodeSession({})
        result=worker.run("open('large.txt','w').write('a'*(128*1024))")
        self.assertEqual(result['status'],'error',result)
        self.assertTrue(all(v['bytes']<=64*1024 for v in result['artifacts']))
        result=CodeSession({}).run("from pathlib import Path\nfor i in range(20): Path(f'x{i}.txt').write_text('a')")
        self.assertEqual(result['status'],'artifact_limit')
        self.assertLessEqual(len(result['artifacts']),16)

    def test_missing_runtime_fails_closed(self):
        with patch('studies.depot0.sandbox.shutil.which',return_value=None):
            result=CodeSession({}).run("raise RuntimeError('must not execute')")
        self.assertEqual(result['status'],'unavailable')


if __name__=='__main__': unittest.main()
