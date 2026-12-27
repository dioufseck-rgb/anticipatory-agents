"""Lossless transport of offline traces in small Git-friendly archive chunks.

Run pack before publication and unpack after cloning. Original files are never
removed by this utility; hashes verify exact restoration. No provider access.
"""
from pathlib import Path
import argparse,hashlib,json,tarfile


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pack(root,limit=1500000,extra_patterns=()):
    root=Path(root).resolve();store=root/'trace_archives';store.mkdir(exist_ok=False)
    files=set(root.rglob('*.jsonl.gz'))
    for pattern in extra_patterns:
        files.update(p for p in root.glob(pattern) if p.is_file() and 'trace_archives' not in p.parts)
    # Per-setting/per-episode detail is redundant with summaries but retained losslessly.
    files.update(root.glob('development-*/setting-*.json'))
    for directory in root.glob('evaluation-*'):
        if directory.is_dir():
            files.update(p for p in directory.glob('*.json') if any(f'-{seed}-' in p.name for seed in range(56000,56008)))
    # Bulky summaries retain every final snapshot; archive them losslessly too.
    files.update(p for p in root.rglob('*.json') if p.stat().st_size > 200000 and 'trace_archives' not in p.parts)
    files=sorted(files)
    groups=[];current=[];size=0
    for p in files:
        if current and size+p.stat().st_size>limit:groups.append(current);current=[];size=0
        current.append(p);size+=p.stat().st_size
    if current:groups.append(current)
    manifest={'format':'depot2-traces-v1','source':'reconstructed offline study','chunks':[],'files':[]}
    for i,group in enumerate(groups):
        archive=store/f'traces-{i:03d}.tar.gz'
        with tarfile.open(archive,'w:gz',compresslevel=6) as tar:
            for p in group:
                rel=str(p.relative_to(root));tar.add(p,arcname=rel,recursive=False)
                manifest['files'].append({'path':rel,'bytes':p.stat().st_size,'sha256':digest(p),'chunk':archive.name})
        manifest['chunks'].append({'name':archive.name,'bytes':archive.stat().st_size,'sha256':digest(archive)})
    (store/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest


def unpack(root,verify_only=False):
    root=Path(root).resolve();store=root/'trace_archives'
    manifest=json.loads((store/'manifest.json').read_text())
    expected={r['path']:r for r in manifest['files']}
    seen=set()
    for chunk in manifest['chunks']:
        archive=store/chunk['name']
        if digest(archive)!=chunk['sha256']:raise ValueError('Archive hash mismatch')
        with tarfile.open(archive,'r:gz') as tar:
            for member in tar:
                if not member.isfile() or member.name not in expected or member.name in seen:raise ValueError('Unexpected archive member')
                target=(root/member.name).resolve()
                if root not in target.parents:raise ValueError('Unsafe archive path')
                data=tar.extractfile(member).read();record=expected[member.name]
                if hashlib.sha256(data).hexdigest()!=record['sha256'] or len(data)!=record['bytes']:raise ValueError('Member hash mismatch')
                if target.exists():
                    if target.read_bytes()!=data:raise ValueError('Existing file differs; refusing overwrite')
                elif not verify_only:
                    target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
                seen.add(member.name)
    if seen!=set(expected):raise ValueError('Missing archive member')
    return {'status':'passed','files':len(seen),'chunks':len(manifest['chunks']),'verify_only':verify_only}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('pack','unpack','verify'));p.add_argument('--root',default='results/depot2-rebuild')
    p.add_argument('--include',action='append',default=[],help='Additional root-relative glob to archive losslessly');a=p.parse_args()
    if a.action=='pack':
        m=pack(a.root,extra_patterns=a.include);print(json.dumps({'files':len(m['files']),'chunks':len(m['chunks'])}))
    else:print(json.dumps(unpack(a.root,a.action=='verify')))
