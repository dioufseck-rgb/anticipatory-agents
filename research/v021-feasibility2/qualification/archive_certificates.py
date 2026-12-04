"""Package complete qualification evidence without discarding raw local receipts."""
from __future__ import annotations
import gzip,hashlib,io,json,os,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent


def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def write_json(path,value):
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.')
    try:
        with os.fdopen(fd,'w') as stream:
            stream.write(json.dumps(value,indent=2,sort_keys=True)+'\n')
            stream.flush();os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)


def archive(source,destination):
    files=sorted(p for p in source.rglob('*') if p.is_file())
    if any(p.is_symlink() for p in files):raise ValueError('Evidence archive cannot contain symlinks')
    fd,temp=tempfile.mkstemp(dir=destination.parent,prefix=destination.name+'.')
    members=[]
    try:
        with os.fdopen(fd,'wb') as raw:
            with gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=9) as compressed:
                with tarfile.open(fileobj=compressed,mode='w') as tar:
                    for path in files:
                        data=path.read_bytes();name=path.relative_to(ROOT).as_posix()
                        info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644;info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=''
                        tar.addfile(info,io.BytesIO(data))
                        members.append({'path':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
            raw.flush();os.fsync(raw.fileno())
        os.replace(temp,destination)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    expected={m['path']:m for m in members}
    with tarfile.open(destination,'r:gz') as reader:
        recovered=reader.getmembers()
        if len(recovered)!=len(expected):raise RuntimeError('Archive member count mismatch')
        for item in recovered:
            if item.name not in expected or not item.isfile():raise RuntimeError('Unexpected archive member')
            data=reader.extractfile(item).read()
            if len(data)!=expected[item.name]['bytes'] or hashlib.sha256(data).hexdigest()!=expected[item.name]['sha256']:
                raise RuntimeError('Archived evidence digest mismatch')
    return {'archive':destination.relative_to(ROOT).as_posix(),'sha256':sha256(destination),'bytes':destination.stat().st_size,'uncompressed_bytes':sum(m['bytes'] for m in members),'members_verified_after_creation':True,'members':members}


def main():
    target=ROOT/'archives';target.mkdir(exist_ok=True)
    archives=[];summaries=[]
    for task in sorted(ROOT.glob('f2_*')):
        if not task.is_dir():continue
        certificates=task/'certificates';summary=certificates/'summary.json'
        revised=task/'certificates_v2/summary.json'
        if revised.exists():
            data=json.loads(revised.read_text())
            if data['completed_checks']==data['required_checks']:
                # Bind unchanged original records, the unknown original effect,
                # the prospective decision, replacement and v2 summary together.
                archives.append(archive(task,target/(task.name+'_certificates_v2.tar.gz')))
                summaries.append(data)
        elif summary.exists():
            data=json.loads(summary.read_text())
            archives.append(archive(certificates,target/(task.name+'_certificates.tar.gz')))
            summaries.append(data)
        preliminary=task/'prequalification_interrupted'
        if preliminary.exists():archives.append(archive(preliminary,target/(task.name+'_prequalification_interrupted.tar.gz')))
    index={'schema':'v021r.qualification_archives.v1','scope':'Q1/Q6 evidence and explicitly interrupted preliminary evidence only; not live study data','raw_local_receipts_retained':True,'archives':archives}
    write_json(ROOT/'archive_index.json',index)
    result={'schema':'v021r.qualification_summary.v1','status':'Q1_Q6_only_other_qualification_gates_separate','candidate_count':8,'Q1_Q6_passed':sum(x['qualified_Q1_Q6'] for x in summaries),'completed_task_certificates':summaries}
    write_json(ROOT/'certificate_summary.json',result)
    print(json.dumps({'archives':len(archives),'compressed_bytes':sum(x['bytes'] for x in archives),'uncompressed_bytes':sum(x['uncompressed_bytes'] for x in archives),'complete_Q1_Q6':result['Q1_Q6_passed']},indent=2))

if __name__=='__main__':main()
