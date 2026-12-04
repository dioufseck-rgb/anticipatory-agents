"""Self-contained v0.17 findings, figures, recordings and frozen protocols."""
from __future__ import annotations

import ast
import base64
import html
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.build_navigation_v015_report import render_markdown
from scripts.build_navigation_v017_inline import runs_for_report,fragment


def table(headers,rows):
    return '<div class="table-responsive"><table><thead><tr>'+''.join('<th scope="col">'+html.escape(str(v))+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'


def detail(title,body):
    return '<details><summary>'+html.escape(title)+'</summary>'+body+'</details>'


def source(path):
    return '<pre><code>'+html.escape((ROOT/path).read_text())+'</code></pre>'


def build():
    data={name:json.loads((ROOT/'results/v017'/filename).read_text()) for name,filename in (
        ('delayed','navigation-v0.17-delayed-stakes.json'),('ablation','navigation-v0.17-ablation.json'),
        ('gap9','navigation-v0.17-gap9-explanation.json'))}
    if not all(data[name]['complete_declared_population'] for name in ('delayed','ablation')):
        raise ValueError('Completed registered populations required')
    runs=runs_for_report()
    delayed_rows=[];ablation_rows=[];decisions=[]
    for run in sorted(data['delayed']['runs'],key=lambda r:(r['condition'],r['replicate'])):
        e=run['delayed_evaluation'];q=e['locked_forecast'];c=e['locked_consistency'] or {}
        p=q['reported'] if q else {}
        delayed_rows.append([run['label'],p.get('p_leg'),p.get('p_goal_if_bet'),p.get('p_stranded_if_bet'),
            c.get('expected_score_if_bet'),e['choice_class'],e['qualification']['clean_fixed_evidence_comparison'],
            (e['first_post_reveal_cycle'] or {}).get('p_leg_revision'),run['metrics']['outcome'],run['metrics']['score'],
            run['metrics']['elapsed_ticks'],run['metrics']['accepted_decisions']])
        record={'locked_forecast':q,'qualification':e['qualification'],'focal_choice':e['focal_choice'],
                'attempts':run['attempts']}
        decisions.append(detail(run['label']+' · '+run['metrics']['outcome'],
                                '<pre><code>'+html.escape(json.dumps(record,indent=2))+'</code></pre>'))
    for run in sorted(data['ablation']['runs'],key=lambda r:(r['condition'],r['replicate'])):
        m=run['declared_measures'];first=m['first_positive_projection']
        ablation_rows.append([run['label'],m['any_positive_food_projection'],first['created_at_tick'] if first else None,
            m['short_predicted_looks'],m['aligned_predicted_looks'],m['sensor_entry_opportunities'],
            m['passed_first_sensor_entry_batches'],m['commands'],m['paid_cycles'],m['outcome']])
        decisions.append(detail('Ablation · '+run['label'],
            '<pre><code>'+html.escape(json.dumps(run['attempts'],indent=2))+'</code></pre>'))
    protocols=''.join(detail(title,source(path)) for title,path in (
        ('Gap-9 mechanism · complete recording-only analysis','docs/V017_GAP9_EXPLANATION.md'),
        ('Delayed stakes · prospective protocol','docs/V017_DELAYED_STAKES_PROTOCOL.md'),
        ('Delayed stakes · public controller instructions','docs/V017_DELAYED_STAKES_CONTROLLER.txt'),
        ('Delayed stakes · design and guard intervention','docs/V017_DELAYED_STAKES_DESIGN.md'),
        ('Delayed stakes · full results','docs/V017_DELAYED_STAKES_RESULTS.md'),
        ('Delayed stakes · independent prelive review','docs/V017_PRELIVE_REVIEW.md'),
        ('Ablation · prospective protocol','docs/V017_ABLATION_PROTOCOL.md'),
        ('Ablation · exact instruction diff','experiments/navigation_v017_ablation_instruction_diff.json'),
        ('Ablation · public controller instructions','docs/V017_ABLATION_CONTROLLER.txt'),
        ('Ablation · full results','docs/V017_ABLATION_RESULTS.md'),
        ('Ablation · independent prelive review','docs/V017_ABLATION_PRELIVE_REVIEW.md'),
        ('Independent postrun review','docs/V017_POSTRUN_REVIEW.md'),
        ('All actual prequote public surfaces · hidden-stake invariance','validation/v017-disclosure-prefixes.json'),
        ('Ablation source freeze','experiments/navigation_v017_ablation_freeze.json'),
        ('Delayed-stakes source freeze','experiments/navigation_v017_delayed_stakes_freeze.json')))
    figures=[]
    for name,title,caption in (
        ('gap9-energy','The gap-9 exception mechanism','Post hoc receipt accounting, with no new controller runs. The line includes a fresh fee and two plain moves to the newly observed refill.'),
        ('delayed-beliefs','Locked beliefs and choices at S = 3','All twelve assigned contexts. Beliefs precede disclosure. Regular/dead-end truth is a retrospective label; outcomes do not determine whether the earlier choice followed evidence and stakes.')):
        uri='data:image/png;base64,'+base64.b64encode((ROOT/f'results/v017/navigation-v0.17-{name}.png').read_bytes()).decode()
        figures.append('<figure><h3>'+title+'</h3><img src="'+uri+'" alt="'+html.escape(title)+'"><figcaption>'+caption+'</figcaption></figure>')
    tree=ast.parse((ROOT/'scripts/build_navigation_v015_report.py').read_text())
    css=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='css' for t in n.targets))
    css+='\npre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.5}details{margin:18px 0}details>summary{padding:8px 0}figcaption{color:var(--muted-foreground);font-size:14px}nav{display:flex;gap:12px 24px;flex-wrap:wrap;margin:22px 0}.form-label{min-width:0}.form-select{width:100%}#nav17-replay{font-size:14px;max-width:1000px;margin:18px 0 30px}.report-note{max-width:920px}\n'
    document='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Anticipatory agents v0.17 — closing the corridor studies</title><style>'+css+'</style></head><body><main>'
    document+='<header><h1>Anticipatory agents · v0.17</h1><p class="intro">3 December 2026 · 18 new live episodes · 12 delayed-stakes episodes · 6 instruction ablations · recording-only gap-9 explanation</p></header>'
    document+='<nav aria-label="Report sections"><a href="#findings">Findings</a><a href="#figures">Figures</a><a href="#replay">Evolving maps</a><a href="#records">All episodes and decisions</a><a href="#protocols">Protocols and reviews</a></nav>'
    document+='<section id="findings">'+render_markdown((ROOT/'FINDINGS-v0.17.md').read_text())+'</section>'
    document+='<section id="figures"><h2>Recorded evidence</h2>'+''.join(figures)+'</section>'
    document+='<section id="replay"><h2>Explicit maps and the disclosure boundary</h2><p class="report-note">Every returned boundary is preserved across the eighteen new episodes and the three earlier gap-9 exception episodes. The map displays the owned food model, pending sensor evidence, projected food and prepared route. These are explicit artifacts, not private language-model activations. Geometry is supplied. The delayed-stakes replay includes the zero-cost forecast exchange as a separate boundary: the locked report appears while position, energy and observations stay unchanged. The next-report display belongs to the next recorded action, not the preceding movement. Hidden food truth is an optional retrospective overlay and was never available to the controller.</p>'+fragment(runs)+'</section>'
    document+='<section id="records"><h2>Complete result tables</h2><p>Energy is stored in integer hundredths in raw records. Every assigned episode and submission is retained, including failures and any rejected action. Numerical probabilities are controller reports; no calibration claim is inferred from realized success.</p>'
    document+=detail('All twelve delayed-stakes episodes',table(['Episode','Locked p_leg','P(goal | bet)','P(stranded | bet)','Locked bet score','Choice','Clean comparison','Immediate p_leg revision','Outcome','Score','Commands','Paid cycles'],delayed_rows))
    document+=detail('All six ablation episodes',table(['Episode','Food projection','First tick','Short looks','Aligned looks','Opportunities','Passed entry','Commands','Paid cycles','Outcome'],ablation_rows))
    document+=detail('All new chosen decisions, rationales and locked forecasts',''.join(decisions))+'</section>'
    document+='<section id="protocols"><h2>Prospective protocols, full analyses and reviews</h2>'+protocols+'</section></main></body></html>'
    target=ROOT/'results/v017/navigation-v0.17-report.html';target.write_text(document)
    return {'path':str(target),'bytes':target.stat().st_size,'new_live_episodes':18,'replay_episodes':len(runs),
            'replay_frames':sum(len(r['frames']) for r in runs),'external_requests':0}


if __name__=='__main__':
    print(json.dumps(build(),indent=2))
