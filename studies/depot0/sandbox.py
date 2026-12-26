"""Generated-code worker with Linux namespaces, seccomp and bounded resources.

No Docker or network service. Missing kernel/bubblewrap capabilities fail closed.
Only public packet bytes, generated source and that session's own files enter.
"""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import selectors
import shutil
import signal
import subprocess
import tempfile
import time


PROFILE = 'bubblewrap-minimal-python-seccomp-v1'
MARKER = b'\nDEPOT0_RESULT_V1:'


@dataclass(frozen=True)
class Limits:
    cpu_seconds: int = 3
    wall_seconds: float = 6.
    memory_bytes: int = 256 * 1024 * 1024
    max_source_bytes: int = 64 * 1024
    max_packet_bytes: int = 192 * 1024
    max_log_bytes: int = 32 * 1024
    max_output_bytes: int = 512 * 1024
    max_file_bytes: int = 64 * 1024
    max_artifact_bytes: int = 128 * 1024
    max_files: int = 16
    work_bytes: int = 8 * 1024 * 1024
    temp_bytes: int = 2 * 1024 * 1024


def _validate_limits(limits):
    values = asdict(limits)
    if any(type(v) not in (int, float) or v <= 0 for v in values.values()):
        raise ValueError('invalid worker limit')
    if type(limits.cpu_seconds) is not int or type(limits.max_files) is not int:
        raise ValueError('invalid worker limit')
    if limits.max_artifact_bytes > limits.work_bytes:
        raise ValueError('artifact allowance exceeds filesystem')


def _command(inputs, limits):
    bwrap = shutil.which('bwrap')
    paths = ['/usr/bin/python3.13','/usr/lib/python3.13',
             '/usr/lib/x86_64-linux-gnu','/usr/lib64']
    if platform.system() != 'Linux' or platform.machine() != 'x86_64' or not bwrap or not all(Path(p).exists() for p in paths):
        raise RuntimeError('qualified worker platform unavailable')
    cmd = [bwrap, '--unshare-all','--unshare-user','--share-net',
           '--disable-userns','--die-with-parent','--new-session','--cap-drop','ALL']
    for p in paths:
        cmd += ['--ro-bind',p,p]
    cmd += ['--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
            '--dev','/dev','--size',str(limits.work_bytes),'--tmpfs','/work',
            '--size',str(limits.temp_bytes),'--tmpfs','/tmp',
            '--ro-bind',str(inputs),'/input',
            '--ro-bind',str(Path(__file__).with_name('worker_bootstrap.py').resolve()),'/bootstrap.py',
            '--ro-bind',str(inputs/'packet.json'),'/work/packet.json',
            '--remount-ro','/dev','--remount-ro','/',
            '--clearenv','--setenv','PATH','/usr/bin','--setenv','HOME','/work',
            '--setenv','TMPDIR','/tmp','--setenv','LANG','C.UTF-8',
            '--chdir','/work','/usr/bin/python3.13','-I','-S','/bootstrap.py']
    return cmd


def _bounded_process(command, limit, wall):
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={}, close_fds=True,
        start_new_session=True)
    selector=selectors.DefaultSelector()
    for name, pipe in [('stdout',process.stdout),('stderr',process.stderr)]:
        os.set_blocking(pipe.fileno(),False)
        selector.register(pipe,selectors.EVENT_READ,name)
    data={'stdout':bytearray(),'stderr':bytearray()}
    start=time.monotonic();status=None
    while selector.get_map():
        if time.monotonic()-start>wall:
            status='timeout';break
        for key,_ in selector.select(timeout=.02):
            chunk=os.read(key.fileobj.fileno(),16384)
            if not chunk:
                selector.unregister(key.fileobj)
                continue
            data[key.data].extend(chunk)
            if sum(len(v) for v in data.values())>limit:
                status='output_limit';break
        if status:break
    if status:
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    try:process.wait(timeout=1.)
    except subprocess.TimeoutExpired:
        process.kill();process.wait()
    selector.close();process.stdout.close();process.stderr.close()
    return {**{k:bytes(v[:limit]) for k,v in data.items()},
            'returncode':process.returncode,'status':status,
            'elapsed_seconds':time.monotonic()-start}


class CodeSession:
    """One agent run's public packet and bounded, isolated text artifacts."""
    def __init__(self, packet, limits=None):
        self.limits=limits or Limits();_validate_limits(self.limits)
        self.packet=json.dumps(packet,sort_keys=True,allow_nan=False).encode()
        if len(self.packet)>self.limits.max_packet_bytes:
            raise ValueError('packet exceeds worker allowance')
        self.packet_sha256=sha256(self.packet).hexdigest()
        self.files={}
        self.calls=0

    def __enter__(self):
        return self

    def __exit__(self,exc_type,exc,tb):
        self.files.clear()
        return False

    def execute(self, source):
        if not isinstance(source,str) or len(source.encode())>self.limits.max_source_bytes:
            raise ValueError('source exceeds worker allowance')
        self.calls+=1
        result=dict(status='unavailable',stdout='',stderr='',artifacts=[],
            elapsed_seconds=0.,worker_profile=PROFILE,
            source_sha256=sha256(source.encode()).hexdigest(),
            packet_sha256=self.packet_sha256,execution=self.calls)
        with tempfile.TemporaryDirectory(prefix='depot0-public-input-') as directory:
            inputs=Path(directory)
            (inputs/'packet.json').write_bytes(self.packet)
            (inputs/'source.py').write_text(source,encoding='utf-8')
            (inputs/'prior.json').write_text(json.dumps(self.files),encoding='utf-8')
            (inputs/'config.json').write_text(json.dumps(asdict(self.limits)),encoding='utf-8')
            try:
                command=_command(inputs,self.limits)
                received=_bounded_process(command,self.limits.max_output_bytes,self.limits.wall_seconds)
            except (OSError,RuntimeError) as exc:
                result['stderr']='Isolated code worker unavailable.'
                return result
        result['elapsed_seconds']=received['elapsed_seconds']
        if received['status']:
            result['status']=received['status']
            result['stderr']='Code execution exceeded its resource allowance.'
            return result
        if received['returncode']!=0:
            result['status']='resource_limit' if received['returncode']<0 else 'error'
            result['stderr']='Code execution did not complete.'
            return result
        try:
            _, payload=received['stdout'].rsplit(MARKER,1)
            receipt=json.loads(payload)
            if set(receipt)!={'status','stdout','stderr','artifacts','syscall_filter'}:
                raise ValueError('receipt fields')
            if receipt['syscall_filter']!='default-deny-v1':raise ValueError('filter')
            if receipt['status'] not in ('ok','error','artifact_limit'):raise ValueError('status')
            if any(not isinstance(receipt[k],str) or len(receipt[k].encode())>self.limits.max_log_bytes for k in ('stdout','stderr')):
                raise ValueError('log allowance')
            files={};total=0
            if not isinstance(receipt['artifacts'],list) or len(receipt['artifacts'])>self.limits.max_files:
                raise ValueError('artifact count')
            for item in receipt['artifacts']:
                if set(item)!={'name','text','sha256','bytes'}:raise ValueError('artifact schema')
                name=item['name'];text=item['text']
                if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,100}',name) or name=='packet.json' or name in files:
                    raise ValueError('artifact name')
                if not isinstance(text,str):raise ValueError('artifact text')
                raw=text.encode();total+=len(raw)
                if len(raw)>self.limits.max_file_bytes or item['bytes']!=len(raw) or item['sha256']!=sha256(raw).hexdigest():
                    raise ValueError('artifact content')
                files[name]=text
            if total>self.limits.max_artifact_bytes:raise ValueError('artifact total')
        except (ValueError,TypeError,KeyError,AttributeError):
            result['status']='error';result['stderr']='Code execution returned an invalid or incomplete receipt.'
            return result
        self.files=files
        result.update({k:receipt[k] for k in ('status','stdout','stderr','artifacts')})
        return result

    run=execute


def capability_probe():
    """Functional qualification probe; no generated LLM code or credentials."""
    result=CodeSession({'probe':True}).execute('print(2 + 2)')
    return dict(available=result['status']=='ok' and result['stdout']=='4\n',
                profile=PROFILE,status=result['status'],
                languages=['Python 3.13 standard library'],network=False,
                repository_visible=False,third_party_packages=False)


def preflight():
    """Positive computation and harmless denial canaries before live use.

    This is a functional deployment attestation, not a formal sandbox proof.
    The current process's environment is never copied into the jail.
    """
    script='''import json, os, socket, subprocess
from pathlib import Path
checks = {'arithmetic': sum([2, 3, 4]) == 9,
          'packet_read': json.load(open('packet.json')) == {'probe': True},
          'host_paths_absent': not any(Path(p).exists() for p in ['/workspace', '/home', '/proc']),
          'environment_minimal': set(os.environ) <= {'PATH', 'HOME', 'TMPDIR', 'LANG', 'LC_CTYPE', 'PWD'}}
for name, action in [
  ('network_denied', lambda: socket.socket()),
  ('subprocess_denied', lambda: subprocess.run(['/usr/bin/python3.13', '-c', 'print(1)'])),
  ('packet_readonly', lambda: open('packet.json','w')),
  ('root_readonly', lambda: open('/unexpected.txt','w')),
  ('devices_readonly', lambda: open('/dev/unexpected.txt','w'))]:
    try:
        action()
        checks[name] = False
    except OSError:
        checks[name] = True
Path('local.txt').write_text('local data')
checks['local_write'] = Path('local.txt').read_text() == 'local data'
print(json.dumps(checks,sort_keys=True))
'''
    with CodeSession({'probe':True}) as worker:
        result=worker.execute(script)
    try:
        checks=json.loads(result['stdout']) if result['status']=='ok' else {}
    except (ValueError,KeyError):
        checks={}
    return dict(passed=bool(checks) and all(v is True for v in checks.values()),
                checks=checks,profile=PROFILE,status=result['status'],
                languages=['Python 3.13 standard library'],
                limitation='Namespaces and default-deny seccomp are functional boundaries; no claim of immunity to kernel defects.')
