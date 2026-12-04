"""Self-contained postrun report with recorded replay, findings and figures."""
from __future__ import annotations
import base64
import html
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.build_navigation_v015_inline import compact


def inline_text(value):
    value=html.escape(value)
    def link(match):
        label,target=match.groups()
        target=target if target.startswith(("https://","http://","#")) else "../../"+target
        return '<a href="'+target+'">'+label+'</a>'
    value=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',link,value)
    value=re.sub(r'`([^`]+)`',r'<code>\1</code>',value)
    return re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',value)


def render_markdown(text):
    """Small dependency-free renderer for this report's bounded source format."""
    lines=text.splitlines();output=[];i=0
    while i<len(lines):
        line=lines[i]
        if not line.strip():i+=1;continue
        if line.startswith('# '):i+=1;continue
        if line.startswith('## '):output.append('<h2>'+inline_text(line[3:])+'</h2>');i+=1;continue
        if line.startswith('### '):output.append('<h3>'+inline_text(line[4:])+'</h3>');i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                row=[c.strip() for c in lines[i].strip('|').split('|')]
                if not all(re.fullmatch(r'[:\- ]+',c or '-') for c in row):rows.append(row)
                i+=1
            content='<div class="table-responsive"><table><thead><tr>'+''.join('<th>'+inline_text(c)+'</th>' for c in rows[0])+'</tr></thead><tbody>'
            content+=''.join('<tr>'+''.join('<td>'+inline_text(c)+'</td>' for c in row)+'</tr>' for row in rows[1:])
            output.append(content+'</tbody></table></div>');continue
        if line.startswith('- '):
            items=[]
            while i<len(lines) and lines[i].startswith('- '):items.append('<li>'+inline_text(lines[i][2:])+'</li>');i+=1
            output.append('<ul>'+''.join(items)+'</ul>');continue
        paragraph=[]
        while i<len(lines) and lines[i].strip() and not lines[i].startswith(('#','|','- ')):
            paragraph.append(lines[i]);i+=1
        output.append('<p>'+inline_text(' '.join(paragraph))+'</p>')
    return '\n'.join(output)


def build():
    output=ROOT/'results/v015';data=json.loads((output/'navigation-v0.15-evidence.json').read_text())
    assert data['summary']['completed_runs']==data['summary']['exact_replays']==4
    source=(ROOT/'scripts/templates/navigation-v015-inline.html').read_text()
    replay=source.replace('__RESOURCE_DATA__',json.dumps(compact(data),separators=(',',':')).replace('<','\\u003c'))
    findings=render_markdown((ROOT/'FINDINGS-v0.15.md').read_text())
    figures=[]
    for name,title in [('energy','Recorded energy and prospective expenditure'),('map-evolution','Food-map construction and repair'),('baselines','Frozen deterministic policy comparison')]:
        filename=f'navigation-v0.15-{name}.png'
        uri='data:image/png;base64,'+base64.b64encode((output/filename).read_bytes()).decode()
        figures.append(f'<section><h2>{title}</h2><img src="{uri}" alt="{title}"></section>')
    rows=[]
    for r in data['baseline_sweep']['rows']:
        values=[r['gap'],'Exception' if r['exception'] else 'Regular',r['policy'],r['outcome'],r['elapsed_ticks'],r['accepted_decisions'],f"{r['energy']/100:.2f}", 'Yes' if r['oracle_feasible_witness'] else 'No witness']
        rows.append('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in values)+'</tr>')
    appendix='<details><summary>All 144 ladder baseline outcomes</summary><div class="table-responsive"><table><thead><tr>'+''.join('<th>'+v+'</th>' for v in ['Gap','Layout','Policy','Outcome','Commands','Cycles','Final energy','Oracle witness'])+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div></details>'
    css='''
    :root{color-scheme:light dark;--background:#ffffff;--foreground:#1c2833;--muted:#e8edf0;--muted-foreground:#536471;--border:#ccd5dc;--primary:#263e49;--primary-foreground:#ffffff;--destructive:#b44249;--viz-series-1:#147d64;--viz-series-2:#b2771d;--viz-series-3:#7660a8;--viz-series-4:#b44249;--font-size-base:14px}
    @media(prefers-color-scheme:dark){:root{--background:#14212a;--foreground:#e4edf1;--muted:#31434f;--muted-foreground:#b5c6ce;--border:#53646f;--primary:#d7e4e9;--primary-foreground:#14212a;--destructive:#f18c92;--viz-series-1:#68cfad;--viz-series-2:#e7b768;--viz-series-3:#b3a0e2;--viz-series-4:#ef9195}}
    *{box-sizing:border-box}body{margin:0;background:var(--background);color:var(--foreground);font:16px/1.6 system-ui,sans-serif}main{max-width:1180px;margin:auto;padding:36px 24px 70px}h1{font-size:32px;line-height:1.2;margin:0 0 12px;font-weight:600}h2{font-size:24px;line-height:1.3;margin:38px 0 16px;font-weight:600}h3{font-size:18px;margin:0;font-weight:500}p{margin:12px 0}a{color:var(--viz-series-1);overflow-wrap:anywhere}code{font-size:.9em;overflow-wrap:anywhere}img{display:block;width:100%;height:auto;margin:15px 0}section{margin-top:30px}.intro{color:var(--muted-foreground)}.table-responsive{overflow:auto}table{border-collapse:collapse;width:100%;margin:16px 0;font-size:14px}th,td{padding:9px 12px;border-bottom:1px solid var(--border);text-align:left;vertical-align:top}th{font-weight:600}.viz-row{display:flex;flex-wrap:wrap;gap:7px 18px;align-items:center}.viz-controls{display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center}.form-label{display:grid;gap:5px}.form-select{font:inherit;border:1px solid var(--border);border-radius:5px;padding:8px;background:var(--background);color:var(--foreground);max-width:100%}.form-check{display:flex;align-items:center;gap:8px}.form-range{width:100%;accent-color:var(--primary)}.btn{font:inherit;padding:8px 14px;border:1px solid var(--border);border-radius:5px;background:var(--background);color:var(--foreground);cursor:pointer}.btn:disabled{opacity:.45}.btn-ghost{border-color:transparent}.text-small{font-size:12px}.tabular-nums{font-variant-numeric:tabular-nums}.progress{height:9px;background:var(--muted);overflow:hidden;border-radius:5px}.progress-bar{height:100%;background:var(--viz-series-1)}.cursor-interaction{cursor:pointer}.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}summary{cursor:pointer;font-weight:600}#resource-replay{font-size:14px;max-width:1000px;padding:18px 0 24px;border-bottom:1px solid var(--border)}@media(max-width:600px){main{padding:22px 14px 45px}h1{font-size:27px}h2{font-size:21px}th,td{padding:7px 8px}.form-select{font-size:16px}.btn{min-height:44px}.table-responsive table{min-width:610px}}
    '''
    document='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Anticipatory agents v0.15 — food, energy and timely control</title><style>'+css+'</style></head><body><main><h1>Anticipatory agents · v0.15</h1><p class="intro">Four recorded live episodes · 180 deterministic controls · exact replay and explicit model history</p><p>Select an episode and step through its control cycles. The map shows the owned food model, returned evidence awaiting integration, and prepared continuation. Rough terrain is underlined; the body is the dark circle. Hidden food truth is a separate dashed-square comparison. The forecast minimum assumes another paid cycle and four-command future batches.</p>'+replay+findings+''.join(figures)+appendix+'<p class="intro">Source freeze: '+html.escape(data['source_freeze']['freeze_sha256'])+'</p></main></body></html>'
    path=output/'navigation-v0.15-report.html';path.write_text(document)
    return {'path':str(path),'bytes':path.stat().st_size,'interactive_frames':sum(len(r['frames']) for r in data['runs']),'baseline_rows':len(rows)}


if __name__=='__main__':print(json.dumps(build(),indent=2))
