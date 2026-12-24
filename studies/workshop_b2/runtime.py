"""Candidate runtimes. Native subprocesses are explicitly NOT a security sandbox."""
from dataclasses import dataclass
from pathlib import Path
import csv,hashlib,io,json,os,subprocess,sys,tempfile,uuid

DEFAULT_IMAGE='situated-build-b2:local'


def default_backend():
    return 'bwrap' if sys.platform.startswith('linux') else 'native'


def bind_mount(source):
    # Docker --mount uses CSV, not shell quoting. Preserve Windows drive letters,
    # spaces and commas as one subprocess argument.
    buf=io.StringIO();csv.writer(buf,lineterminator='').writerow(
        ['type=bind','src='+str(source),'dst=/candidate/model.py','readonly'])
    return buf.getvalue()


@dataclass(frozen=True)
class Runtime:
    backend: str
    identifier: str

    def run(self,source,requests,timeout=35):
        source=Path(source).resolve()
        if self.backend=='native':
            # A clean environment avoids accidentally forwarding API keys.
            # It does not prevent candidate access to host files or networking.
            with tempfile.TemporaryDirectory(prefix='b2-worker-') as folder:
                allowed={'SYSTEMROOT','WINDIR','COMSPEC','SYSTEMDRIVE','PATH','LANG','LC_ALL','LC_CTYPE'}
                env={k:v for k,v in os.environ.items() if k.upper() in allowed}
                env.update(HOME=folder,USERPROFILE=folder,TEMP=folder,TMP=folder)
                cmd=[sys.executable,'-I','-B','-X','utf8',
                     str(Path(__file__).with_name('worker.py').resolve()),str(source)]
                return subprocess.run(cmd,input=json.dumps(requests),text=True,encoding='utf-8',
                    capture_output=True,timeout=timeout,cwd=folder,env=env)
        if self.backend=='bwrap':
            from studies.model_build.isolation import command
            cmd,fd=command(source,Path(__file__).with_name('worker.py').resolve())
            try:
                return subprocess.run(cmd,input=json.dumps(requests),text=True,encoding='utf-8',
                    capture_output=True,timeout=timeout,pass_fds=(fd,))
            finally:os.close(fd)
        if self.backend!='docker':raise ValueError('Unsupported isolated runtime')
        name='b2-'+uuid.uuid4().hex
        cmd=['docker','run','--name',name,'--rm','-i','--network','none',
             '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
             '--memory','256m','--cpus','1','--pids-limit','32','--user','65534:65534',
             '--tmpfs','/tmp:rw,noexec,nosuid,size=16m','--workdir','/tmp',
             '--mount',bind_mount(source),self.identifier,
             'python','-I','/app/worker.py','/candidate/model.py']
        try:
            # No pass_fds, Unix APIs, shell interpolation, credential environment
            # forwarding, repository mounts or host-side candidate imports.
            return subprocess.run(cmd,input=json.dumps(requests),text=True,encoding='utf-8',
                                  capture_output=True,timeout=timeout)
        finally:
            try:subprocess.run(['docker','rm','-f',name],capture_output=True,timeout=10)
            except (OSError,subprocess.SubprocessError):pass


def resolve(backend='auto',image=DEFAULT_IMAGE):
    if backend=='auto':backend=default_backend()
    if backend=='native':
        details={'backend':'native','python':sys.version,'platform':sys.platform,
                 'runtime_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                 'worker_sha256':hashlib.sha256(Path(__file__).with_name('worker.py').read_bytes()).hexdigest()}
        return Runtime('native','native:'+hashlib.sha256(json.dumps(details,sort_keys=True).encode()).hexdigest())
    if backend=='bwrap':
        if not sys.platform.startswith('linux'):
            raise RuntimeError('bubblewrap requires Linux; use --runtime native or docker on Windows')
        from studies.model_build.isolation import identity
        return Runtime('bwrap',identity())
    if backend!='docker':raise ValueError('Unknown runtime')
    try:
        info=subprocess.run(['docker','info','--format','{{.OSType}}'],check=True,
                            capture_output=True,text=True,timeout=20)
        if info.stdout.strip()!='linux':raise RuntimeError('Switch Docker Desktop to Linux containers')
        result=subprocess.run(['docker','image','inspect','--format','{{.Id}}',image],
                              check=True,capture_output=True,text=True,timeout=20)
    except (OSError,subprocess.SubprocessError) as exc:
        raise RuntimeError('Start Docker Desktop with Linux containers and build the B2 image; see docs/WINDOWS_B2.md') from exc
    digest=result.stdout.strip()
    if not digest.startswith('sha256:'):raise RuntimeError('Docker image identity unavailable')
    return Runtime('docker',digest)
