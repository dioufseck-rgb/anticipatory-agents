"""Self-contained final v0.18 report with exact tables and complete responses."""
from pathlib import Path
import ast
import base64
import html
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.build_navigation_v015_report import render_markdown
from scripts.build_navigation_v018_inline import runs_for_report,fragment


def table(headers,rows):
    def cell(value):
        if value is None:return '—'
        if isinstance(value,float):return f'{value:.6g}'
        if isinstance(value,(dict,list)):return json.dumps(value,separators=(',',':'))
        return str(value)
    return '<div class="table-responsive"><table><thead><tr>'+''.join('<th scope="col">'+html.escape(str(h))+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(cell(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'


def detail(title,body):
    return '<details><summary>'+html.escape(title)+'</summary>'+body+'</details>'


def code(value):
    return '<pre><code>'+html.escape(value if isinstance(value,str) else json.dumps(value,indent=2,allow_nan=False))+'</code></pre>'


def build():
    studies={s:json.loads((ROOT/f'results/v018/navigation-v0.18-{s}.json').read_text()) for s in ('ladder','ablation','declarations','cue')}
    if not all(d['complete_declared_population'] for d in studies.values()):
        raise ValueError('All four complete declared populations are required')
    replay=runs_for_report();records=[];tables=[]
    for study,data in studies.items():
        rows=[]
        for run in sorted(data['runs'],key=lambda r:(r['condition'],r['replicate'])):
            m=run['metrics'];base=[run['label'],m['outcome'],m['elapsed_ticks'],m['accepted_decisions'],m['rejected_submissions']]
            evaluation=run.get('frontier_evaluation')
            if evaluation:
                f=evaluation['forecast_evaluation'] or {};p=evaluation['paired_comparison'] or {}
                rows.append(base+[f.get('eligible'),f.get('focal_p_food'),f.get('p_leg'),p.get('post_reported',{}).get('p_leg'),evaluation['immediate_choice'],p.get('locked_consistency',{}).get('binary_consistent'),f.get('public_data_references'),f.get('true_focal_rate'),f.get('focal_outcome')])
            elif study=='ablation':
                e=run['ablation_evaluation']
                rows.append(base+[run['arm'],e['first_positive_projection_cycle'],e['station_aligned_entries'],e['station_entry_opportunities'],e['station_short_aligned_entries']])
            else:
                rows.append(base+[run['declarations_evaluation']['fields']])
            attempts=[]
            for a in run['attempts']:
                attempts.append({k:a[k] for k in ('attempt','accepted','error','before_tick','after_tick','raw_response_text','raw_response_base64','response_sha256','result')})
            body=code({'session':run['session'],'domain':run['domain'],'metrics':m})
            if evaluation:
                body+=detail('Recorded frontier, forecast, paired comparison and intervening evidence',code({k:evaluation[k] for k in ('frontier_record','forecast_evaluation','paired_comparison','first_later_bet_or_stop')}))
            body+=detail('Every submitted response, rationale, anticipation and result',code(attempts))
            records.append(detail(study.title()+' · '+run['label']+' · '+m['outcome'],body))
        headers=['Episode','Outcome','Commands','Paid cycles','Rejected']
        if study in ('ladder','cue'):headers+=['Forecast eligible','Pre p_food','Pre p_leg','Post p_leg','Immediate choice','Binary consistent','Observed-data references','True focal rate','Focal draw']
        elif study=='ablation':headers+=['Arm','First projection cycle','Aligned entries','Entry opportunities','Short aligned entries']
        else:headers+=['Declaration confusion counts']
        tables.append(detail(study.title()+' · all '+str(len(rows))+' assigned contexts',table(headers,rows)))
    semantic=json.loads((ROOT/'results/v018/navigation-v0.18-semantic-coding.json').read_text())
    semantic_fields=('first_type_model_selection','first_type_conditional_claim','first_type_difference_claim','first_quantitative_conditional','first_pooling_statement')
    cue_semantic_table=table(['Condition','Context','Model selection n','Type-linked claim n','Empirical contrast n','Numerical conditional n','Pooling/borrowing n','Origin code'],
        [[r['condition'],r['replicate']]+[None if r[field] is None else r[field]['observed_station_n'] for field in semantic_fields]+[r['origin_code']] for r in semantic['cue']])
    plain_semantic_table=table(['Condition','Context','Explicit expectation','Ambiguous expectation'],
        [[r['condition'],r['replicate'],r['explicit_expectation'],r['ambiguous_expectation']] for r in semantic['plain']])
    figures=[]
    for name,title,caption in [
        ('variant-outcomes','Eight deterministic rule combinations','All 768 grid rollouts. Outcome gains and losses are counted against the unchanged projector-look rule. The Bet intervention changes early acquisition as well as later fallback.'),
        ('evidence-ladder','Evidence, pre-disclosure beliefs and choices','All 24 assigned ladder contexts. Near-threshold reports remain separate. The pre/post pair spans a physical batch, so a shift is not a causal estimate of the stake disclosure.'),
        ('cue-scores','Forecast performance on the seeded food worlds','Controller and both references are scored on the same eligible public-data forecasts. The hidden rate family is never used to choose the controller’s estimator.'),
        ('cue-forecasts','Every stochastic forecast and focal draw','All 30 assignments are retained, including missing or ineligible frontier forecasts. Generating rates and focal outcomes are retrospective evaluation data.')]:
        uri='data:image/png;base64,'+base64.b64encode((ROOT/f'results/v018/navigation-v0.18-{name}.png').read_bytes()).decode()
        figures.append('<figure><h3>'+title+'</h3><img src="'+uri+'" alt="'+html.escape(title)+'"><figcaption>'+caption+'</figcaption></figure>')
    protocol_paths=['docs/V018_STUDY_PLAN.md','docs/V018_VARIANTS_PROTOCOL.md','docs/V018_VARIANTS_RESULTS.md',
        'docs/V018_LADDER_PROTOCOL.md','docs/V018_LADDER_RESULTS.md','docs/V018_CUE_PROTOCOL.md','docs/V018_CUE_RESULTS.md','docs/V018_FRONTIER_ENGINE.md',
        'docs/V018_FRONTIER_CONTROLLER.txt','docs/V018_ABLATION_PROTOCOL.md','docs/V018_ABLATION_RESULTS.md','docs/V018_ABLATION_N_CONTROLLER.txt',
        'docs/V018_ABLATION_P_CONTROLLER.txt','docs/V018_DECLARATIONS_PROTOCOL.md','docs/V018_DECLARATIONS_RESULTS.md','docs/V018_DECLARATIONS_CONTROLLER.txt',
        'docs/V018_SEMANTIC_CODING.md','docs/V018_PRELIVE_REVIEW.md','docs/V018_REPORTING_REVIEW.md','docs/V018_POSTRUN_REVIEW.md']
    protocol_paths += [f'experiments/navigation_v018_{s}_freeze.json' for s in ('variants','ladder','ablation','declarations','cue')]
    protocols=''.join(detail(p,code((ROOT/p).read_text())) for p in protocol_paths)
    tree=ast.parse((ROOT/'scripts/build_navigation_v015_report.py').read_text())
    css=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='css' for t in n.targets))
    css+='\npre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.5}details{margin:18px 0}details>summary{padding:8px 0}figcaption{color:var(--muted-foreground);font-size:14px}nav{display:flex;gap:12px 24px;flex-wrap:wrap;margin:22px 0}.form-label{min-width:0}.viz-controls>.form-label{flex:1 1 240px}.form-select{width:100%}#nav18-replay{font-size:14px;max-width:1000px;margin:18px 0 30px}.report-note{max-width:920px}figure{margin:30px 0}\n'
    doc='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Anticipatory agents v0.18 — food beliefs from data</title><style>'+css+'</style></head><body><main>'
    doc+='<header><h1>Anticipatory agents · v0.18</h1><p class="intro">3 December 2026 · 69 new live episodes · 768 deterministic variant rollouts · all assigned contexts retained</p></header>'
    doc+='<nav aria-label="Report sections"><a href="#findings">Findings</a><a href="#figures">Figures</a><a href="#replay">Evolving maps</a><a href="#records">Every episode</a><a href="#coding">Statement coding</a><a href="#protocols">Protocols and reviews</a></nav>'
    doc+='<section id="findings">'+render_markdown((ROOT/'FINDINGS-v0.18.md').read_text())+'</section>'
    doc+='<section id="figures"><h2>Recorded comparisons</h2>'+''.join(figures)+'</section>'
    doc+='<section id="replay"><h2>Explicit maps through experience</h2><p class="report-note">Every returned interaction boundary appears for all 69 new episodes and the six historical gap-9 baseline episodes. These are recorded explicit models and public receipt memories, rather than private neural activations. The known corridor wraps at narrow widths. Plain-arm episodes have no formal searched route. The next forecast belongs to the next recorded accepted submission; rejected attempts are labelled separately. Locked forecasts appear after the frontier return. The retrospective food overlay was unavailable to the controllers.</p>'+fragment(replay)+'</section>'
    doc+='<section id="records"><h2>All assigned episodes and submitted decisions</h2><p>Energy is stored in integer hundredths in raw records. The tables retain every assignment, including failures, early stops and missing qualifying forecasts. Complete request packets and exact source bytes are in the accompanying archive.</p>'+''.join(tables)+detail('All complete submitted response texts and native results',''.join(records))+'</section>'
    doc+='<section id="coding"><h2>Post-hoc semantic reading</h2><p>Statement coding reads prospective text. It is separately labelled as post hoc and is never inferred from the realised goal outcome. The n columns count introductory stations observed before the first coded statement, not decision cycles. Broad claim codes include tentative and weakly specified assessments; original notes retain their interpretive limits. Each episode has one coder, with disjoint assignments.</p>'+detail('First statements in every cue context',cue_semantic_table)+detail('Every plain-arm expectation code',plain_semantic_table)+detail('All original codes, exact quotations and review notes',code(semantic))+'</section>'
    doc+='<section id="protocols"><h2>Frozen protocols and independent reviews</h2>'+protocols+'</section></main></body></html>'
    target=ROOT/'results/v018/navigation-v0.18-report.html';target.write_text(doc)
    return {'path':str(target),'bytes':target.stat().st_size,'new_live_episodes':69,'replay_episodes':len(replay),'replay_frames':sum(len(r['frames']) for r in replay),'external_requests':0}


if __name__=='__main__':
    print(json.dumps(build(),indent=2))
