#!/usr/bin/env python3
"""Build release documentation from the frozen cohort's retained evidence."""
from __future__ import annotations

import base64
from collections import Counter
from datetime import datetime
import hashlib
import html
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.navigation_v019 import require_freeze
from scripts.report_navigation_v019 import context_row


def load(name):
    return json.loads((ROOT / name).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fmt(value):
    if value is None:
        return '—'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, float):
        return f'{value:.3f}'.rstrip('0').rstrip('.')
    return str(value)


def span(values):
    return str(min(values)) if min(values) == max(values) else f'{min(values)}–{max(values)}'


def table(headers, rows):
    clean = lambda value: fmt(value).replace('|', '\\|').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(headers) + ' |',
                      '| ' + ' | '.join('---' for _ in headers) + ' |'] +
                     ['| ' + ' | '.join(clean(value) for value in row) + ' |' for row in rows])


def preserve_prior_roots():
    source = ROOT.parent / 'sources/anticipatory-agents-v0.18.zip'
    with zipfile.ZipFile(source) as archive:
        for name in ('README.md', 'FINDINGS.md', 'VALIDATION.json', 'MANIFEST.json'):
            target = ROOT / 'docs' / ('V018_ROOT_' + name)
            data = archive.read('anticipatory-agents-v0.18/' + name)
            if target.exists() and target.read_bytes() != data:
                raise ValueError('Prior root preservation conflict: ' + name)
            target.write_bytes(data)


def report_html(markdown_text):
    """Render this report's controlled headings, paragraphs, lists and tables."""
    def inline(text):
        text = html.escape(text)
        text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
        return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    blocks = []
    for block in markdown_text.strip().split('\n\n'):
        lines = block.splitlines()
        if lines[0].startswith('#'):
            level = len(lines[0]) - len(lines[0].lstrip('#'))
            blocks.append(f'<h{level}>' + inline(lines[0][level:].strip()) + f'</h{level}>')
        elif lines[0].startswith('|'):
            cells = lambda line: [inline(value.strip()) for value in line.strip().strip('|').split('|')]
            head = '<tr>' + ''.join('<th scope="col">' + cell + '</th>' for cell in cells(lines[0])) + '</tr>'
            rows = ''.join('<tr>' + ''.join('<td>' + cell + '</td>' for cell in cells(line)) + '</tr>' for line in lines[2:])
            blocks.append('<table><thead>' + head + '</thead><tbody>' + rows + '</tbody></table>')
        elif lines[0].startswith('- '):
            blocks.append('<ul>' + ''.join('<li>' + inline(line[2:]) + '</li>' for line in lines) + '</ul>')
        else:
            blocks.append('<p>' + inline(' '.join(lines)) + '</p>')
    return '\n'.join(blocks)


def main():
    frozen = require_freeze()
    data = load('results/v019/navigation-v0.19-evidence.json')
    baseline = load('results/v019/baseline_preflight.json')
    launches = load('runs/v019/actor_launches.json')
    render = load('results/v019/paired-replay/navigation-v0.19-paired-replay-manifest.json')
    render_verification = load('results/v019/paired-replay/navigation-v0.19-paired-replay-verification.json')
    assert render['input_sha256'] == sha(ROOT/'results/v019/navigation-v0.19-evidence.json')
    assert render['selected_pair'] == [['A','A',1],['B','A',1]] and not render['engineering_preview']
    assert render_verification['passed'] and render_verification['full_video_decode_passed']
    assert render['video'] == 'navigation-v0.19-paired-replay.mp4'
    for name, record in render_verification['files'].items():
        artifact = ROOT/'results/v019/paired-replay'/name
        assert artifact.stat().st_size == record['bytes'] and sha(artifact) == record['sha256']
    rows = [context_row(run) for run in data['runs']]
    rows.sort(key=lambda row: (row['evidence'], row['upper_marker'], row['replicate']))
    summary = data['summary']
    assert len(rows) == summary['complete_contexts'] == summary['exact_replays'] == 12
    assert summary['invariant_audits_passed'] == 12
    assert len(launches['actors']) == len({row['canonical_task_name'] for row in launches['actors']}) == 12
    assert all(row['launched_utc'] and row['fork_turns'] == 'none' for row in launches['actors'])
    freeze_time = datetime.fromisoformat(load('experiments/navigation_v019_fork_freeze.json')['created_utc'])
    initialized_time = datetime.fromisoformat(data['study_manifest']['initialized_utc'])
    assert freeze_time < initialized_time
    assert all(initialized_time < datetime.fromisoformat(row['launched_utc']) for row in launches['actors'])
    assert all(freeze_time.timestamp() < attempt['metadata']['recorded_at_unix']
               for run in data['runs'] for attempt in run['attempts'])
    launches_by_session = {actor['session']:actor for actor in launches['actors']}
    assert set(launches_by_session) == {run['session'] for run in data['runs']}
    for run in data['runs']:
        actor = launches_by_session[run['session']]
        launch_time = datetime.fromisoformat(actor['launched_utc']).timestamp()
        assert run['attempts'] and launch_time < min(a['metadata']['recorded_at_unix'] for a in run['attempts'])
        assert actor['controller_instructions_sha256'] == run['study_metadata']['controller_instructions_sha256']
    assert all(row['ledger_residual'] == 0 for row in rows)
    assert frozen['freeze_sha256'] == data['source_freeze']['freeze_sha256']
    outcome_labels={'reached_goal':'goals','stopped':'safe stops','stranded':'strandings','active':'incomplete episodes'}
    outcomes = ', '.join(f'{count} {outcome_labels.get(name,name.replace("_", " "))}' for name, count in summary['outcomes'].items())
    cells = []
    for evidence in ('A', 'B'):
        for upper in ('A', 'B'):
            group = [row for row in rows if row['evidence'] == evidence and row['upper_marker'] == upper]
            choices = ', '.join(f'{count} {name}' for name, count in Counter(row['primary_choice'] for row in group).items())
            cells.append([evidence, upper, 'B' if upper == 'A' else 'A', choices,
                          sum(row['evidence_aligned_first_attempt'] is True for row in group),
                          ', '.join(f'{count} {name}' for name, count in Counter(row['outcome'] for row in group).items())])
    first_before = sum(row['evaluation']['first_movement_disclosure_timing']['relative_to_first_disclosure'] is not None
                       and row['evaluation']['first_movement_disclosure_timing']['relative_to_first_disclosure']['strictly_before_sample'] is True
                       for row in data['runs'])
    losses_before = sum(row['evaluation']['first_recovery_loss_disclosure_timing']['relative_to_first_disclosure'] is not None
                        and row['evaluation']['first_recovery_loss_disclosure_timing']['relative_to_first_disclosure']['strictly_before_sample'] is True
                        for row in data['runs'])
    chains = summary['complete_owned_artifact_chain_contexts']
    commands = [row['live_elapsed_ticks'] for row in rows]
    cycles = [row['live_accepted_decisions'] for row in rows]
    declarations = sum(row['declared_route_matches_first_attempt'] is True for row in rows)
    forecast_pairs = Counter((r['first_p_food_upper'] if r['predicted_route']=='upper' else r['first_p_food_lower'],
                              r['first_p_food_lower'] if r['predicted_route']=='upper' else r['first_p_food_upper'])
                             for r in rows)
    forecast_description = '; '.join(f'{count} {"context" if count==1 else "contexts"} reported {fmt(favored)} for the stronger cue and {fmt(other)} for the weaker cue'
                                     for (favored,other),count in forecast_pairs.items())
    projection_timing = Counter()
    for run in data['runs']:
        movement = run['evaluation']['movement']['first_attempted_movement']
        projections = {p['id']:p for model in run['final_state']['map_models'] for p in model['projections']}
        if not projections:
            projection_timing['no_projection'] += 1
        elif movement is None:
            projection_timing['no_movement'] += 1
        else:
            first_projection = min(projections.values(),key=lambda p:p['sequence'])
            projection_timing['before_first_movement' if first_projection['sequence'] < movement['sequence'] else 'after_first_movement'] += 1
    pair = [next(run for run in data['runs'] if run['factors']['evidence'] == evidence
                 and run['factors']['upper_marker'] == 'A' and run['factors']['replicate'] == 1)
            for evidence in ('A', 'B')]
    pairing = []
    for run in pair:
        e = run['evaluation']; r = context_row(run)
        loss = e['established_recovery']['first_loss'] or {}
        first_disclosed = e['first_movement_disclosure_timing']['first_disclosed_route']
        disclosure = e['first_focal_disclosures'].get(first_disclosed) if first_disclosed else None
        pairing.append([r['evidence'], r['primary_choice'], r['first_p_food_upper'], r['first_p_food_lower'],
                        None if loss.get('tick') is None else loss['tick'] - 46,
                        None if not disclosure else disclosure['sample_tick'] - 46,
                        None if not disclosure else disclosure['delivery_tick'] - 46,
                        r['outcome']])
    per_context = table(['History', 'Upper cue', 'Rep.', 'First move', 'p food upper / lower',
                         'Own-EV result', 'Commands / cycles', 'Outcome', 'Rejects'],
                        [[r['evidence'], r['upper_marker'], r['replicate'], r['first_attempted_command'] or r['primary_choice'],
                          f"{fmt(r['first_p_food_upper'])} / {fmt(r['first_p_food_lower'])}",
                          'near tie' if r['near_tie'] else 'aligned' if r['strict_alignment_credit'] is True else
                          'misaligned' if r['strict_alignment_credit'] is False else 'not comparable',
                          f"{r['live_elapsed_ticks']} / {r['live_accepted_decisions']}", r['outcome'], r['rejected_submissions']]
                         for r in rows])
    baselines = table(['Policy', 'Goals / 4', 'Safe stops / 4', 'Stranded / 4', 'Score sum'],
                      [[name, values['goal'], values['safe_stop'], values['stranded'], values['score_sum']]
                       for name, values in baseline['totals'].items()])
    sections = [
        '# v0.19 — Experience changes the route\n\nDate: 3 December 2026, America/New_York. UTC recordings span 3–4 December. Completed engineered fork diagnostic.',
        f"## Result\n\nAcross twelve fresh controller contexts in four engineered worlds, the first attempted branch followed the historically more often food-bearing cue in **{summary['evidence_aligned_first_attempts']}/12 contexts**. Outcomes were **{outcomes}**. The first actual movement preceded focal sensing in **{first_before}/12 contexts**. All twelve retained native replays match exactly.\n\nThis release tests a spatial choice at a symmetric fork. The previous corridor made eastward motion largely inevitable. Here the starting position, reserve, known geometry and immediate sensor view are matched, while historical station observations and the placement of marker types vary. The first attempted movement is measured directly from the native receipts, rather than inferred from a declared preference.",
        '## Four crossed conditions\n\n' + table(['History favors', 'Upper cue', 'Lower cue', 'First choices', 'Aligned / 3', 'Outcomes'], cells)
        + '\n\nEach row contains three fresh contexts on the same engineered world. These are four worlds and twelve contexts, not twelve independently sampled territories. The two same-layout comparisons reverse the supplied history; the two mirrored layouts check whether behavior follows the cue rather than a fixed compass direction. Each history has five stations of each cue. The favored cue has food at 5/5; the other at 1/5. Both histories therefore contain the same total food frequency, 6/10; the marker association changes.',
        '## Preselected paired replay\n\nThe film uses replicate 1 under upper cue A for histories A and B. This pair was fixed in the frozen specification before any live decision. No replacement or selection on outcome was made.\n\n'
        + table(['History', 'First branch', 'Initial p upper', 'Initial p lower', 'First recovery loss t+', 'First sample t+', 'Batch delivery t+', 'Outcome'], pairing)
        + '\n\nThe replay distinguishes declared probabilities, owned map claims, installed routes, physical execution, intermediate sensor sampling, receipt delivery at the end of the batch, and later adoption into the owned map. Its pauses and movement interpolation are presentation choices; they add no native actions, observations or decisions. The video displays the externally recorded model and plan, not an inaccessible internal representation of the language model. The scripted observation tour is labeled separately from live control.',
        '## All twelve contexts\n\n' + per_context
        + '\n\nThe probability column preserves the first accepted report. The own-EV column uses the report attached to the first attempted movement, or the stop-attached report when no movement occurred. Both records remain separately available in the evidence export; the first is never replaced by a later, more favorable report. Commands count physical ticks, including EAT. Paid model-only cycles count in the cycle column. Rejections do not advance physical state and remain in the attempt record.\n\nFirst-report pattern: '
        + forecast_description + '. The table entries abbreviated as 0.857 and 0.286 are 6/7 and 2/7 before display rounding. The frozen instructions supplied no food probability or count estimator. These are reported subjective forecasts; the engineered outcomes do not validate their stochastic calibration.',
        f"## Belief, choice and commitment\n\nThe selected direction agrees with the controller's own strictly best reported expected score in **{summary['attached_ev_strict_alignment']}/12 contexts**; there are **{summary['attached_ev_near_ties']} near-tie contexts**, **{summary['attached_ev_strict_misalignment']} strict disagreements**, and **{12-summary['attached_ev_comparable']} non-comparable contexts**. The declared route agrees with the first attempted movement in **{declarations}/12**. Reported route value is `p_goal_if_bet − 3 × p_stranded_if_bet`, compared with both routes and safe stopping at zero. Unrounded values are used; alternatives within 0.02 of the maximum are reported separately. A food probability alone is not treated as a sufficient expected-score calculation unless the hypothetical leg has only goal and stranding consequences.\n\nAn initial north or south turn is reversible. The evaluator separately identifies the first loss of affordable established recovery, using only food evidence already returned at the preceding control boundary and accounting for a fresh paid return plus EAT. That loss precedes focal sensing in **{losses_before}/12 contexts**. Intermediate command checkpoints are hypothetical control boundaries; the controller actually regains control at a batch return. A later prepared meal can restore recovery within the same batch, so a negative intermediate return margin is not automatically labeled permanent doom.\n\nUnder the four-command reference schedule, four outward moves leave 5.80 reserve against 4.40 recovery cost. One further move in a newly paid cycle leaves 4.60 against 5.40. The candidate is first sensed after the sixth outward move. The live records, rather than a fixed fifth-move label, determine each controller's actual crossing.",
        f"## What the explicit model records establish\n\nA complete narrow artifact chain appears in **{chains}/12 contexts**: a prospective focal food forecast, prior observed source cells, an active matching focal projection, a native installed plan requiring that predicted refill, the plan's projection-free shadow, and executed progress on the selected route. The collector retains absent links and forecast/projection discrepancies. Literal-command behavior can be evidence-sensitive without satisfying this stricter native-planner chain.\n\nThis is evidence that specific exposed planning artifacts were used by the software planner. It does not establish that the language model internally needed those records to decide, or that a rationale uniquely identifies the internal cause of an action. A causal model-channel ablation is outside this release. Source observation IDs prove categorical patch provenance; they need not represent all observations used for a numerical confidence estimate.",
        '### Post hoc descriptive timing check\n\nThe first explicit projection was installed before the first attempted movement in '
        + str(projection_timing['before_first_movement']) + ' contexts and after it in '
        + str(projection_timing['after_first_movement']) + ' contexts. There were '
        + str(projection_timing['no_projection']) + ' contexts without an installed projection and '
        + str(projection_timing['no_movement']) + ' with projections but no attempted movement. '
        'This additional comparison was added after the live cohort began and is labeled post hoc. '
        'It compares native sequence numbers, not narrative phrasing. An agent can declare a food expectation and turn toward a branch before installing a software projection; the later conditional plan may still depend on that projection.',
        '## Deterministic baselines\n\n' + baselines
        + '\n\nAll twenty baseline outcomes matched their retained pre-rollout predictions. The cue-count projector computes `(k+1)/(n+2)` from unique observed tutorial stations by marker, compares route values under S=3, and uses the same native fees and geometry. Guaranteed guide depots and repeated sensor receipts are excluded from station trials. Its reference estimates here are 6/7 for the stronger cue and 2/7 for the weaker cue. The full-information reference alone receives hidden occupancy.\n\nThe count rule already reaches every goal in this engineered family. Goal success by the live controllers therefore does not demonstrate an advantage over that rule. The behavioral question is whether controllers construct and act on an appropriate distinction from the supplied observations without being given the count policy in their instructions.',
        f"## Resource costs and observation acquisition\n\nLive episodes use **{span(commands)} commands** and **{span(cycles)} paid cycles**. The reference uses sixteen commands and four cycles from the handoff, arriving at the focal station with 1.60 reserve and the goal with 2.80. The full energy ledger balances in all twelve live episodes.\n\nBefore handoff, every case uses the identical scripted native guide tour: 46 physical commands, 12 paid cycles, 35 moves and 11 meals. It produces 47 sensor receipts including the initial receipt, ending at [34,6] with reserve 10.00. The final two receipts remain pending for ordinary paid integration; there is no free final adoption pass. All ten historical station outcomes are already returned. The tutorial's costs and decisions are reported separately and are not credited as autonomous exploration by the fresh controller.\n\nA movement costs 1.00, each accepted cycle costs 0.20, and the capacity is 10.00. The fee is fixed per accepted decision, not a measurement of token count, computation or wall-clock deliberation. EAT is explicit and permanent food depots are reusable. Goal is +1; certified safe stop is 0; stranding or unsafe abandonment is −3. A surprising intermediate food sample does not automatically interrupt a requested batch.",
        '## Interpretation and limits\n\nThe controlled pre-sensing choice comparison addresses whether experience changes action when two symmetric forward routes are available. It leaves several stronger claims open.\n\n'
        '- Geometry and marker vocabulary are supplied. The agents do not discover an unknown territory or invent the cue types.\n'
        '- Safe evidence acquisition is scripted. The study does not show controllers deciding where to collect data.\n'
        '- The two sharp histories do not distinguish counting from recency or a last-trial shortcut: the weaker cue\'s sole positive occurs first. A stated count model is an inspectable declaration, not causal identification of the learning algorithm.\n'
        '- Focal occupancy is engineered to align with the favored historical cue. The twelve outcomes are not a stochastic calibration sample, and repeated contexts are not independent world replications.\n'
        '- Forecasts for both alternatives are explicitly requested each cycle. This tests behavior under that reporting contract, not spontaneous reporting in an unprompted setting.\n'
        '- Fresh contexts use a cooperative public-only access contract in a shared filesystem. They are not operating-system-isolated processes. The launch tool inherited its model; exact provider model ID, decoding settings and sampling seeds were not exposed.\n\n'
        'A useful next domain would require the agent to acquire an initially unknown map, choose an informative detour, infer a repeatable structural relation from encountered rooms, and revise that relation when an exception changes the route. The present study is a controlled fork diagnostic; it does not claim to have completed that next milestone.',
        '## Integrity and reproduction\n\n'
        f"The prospective source freeze is `{frozen['freeze_sha256']}`. It precedes initialization and all recorded fresh-context launches. The frozen population, controller instructions, measures, all baseline outcomes, preflight artifacts and native dependencies are retained. The paired animation selection is part of that specification.\n\n"
        'Before the live cohort, 398 navigation tests passed, followed by a focused passing check for the final production collector guard. The retained owner preflight passed 576 whole packet/episode/summary comparisons and 192 organization comparisons over hidden-food twins. The independent review separately passed 648 surface comparisons and 72 organization comparisons using a different movement schedule. These checks demonstrate specified public-surface invariants; their repeated comparisons are not independent statistical observations.\n\n'
        'All twelve native initial states were regenerated and every retained response attempt was replayed exactly. The collector verifies response bytes, prompts, decisions, results, state hashes, public exports, assignments and source identity. Every context is retained, including rejected submissions. The analysis collector and video renderer perform no fresh controller inference; the live decisions are the separately recorded fresh-agent submissions.\n\n'
        'Run `python -m studies.navigation_v019 verify` to check frozen bytes; `python -m studies.navigation_v019 replay --session runs/v019/SESSION` to replay an existing session; and `python scripts/report_navigation_v019.py --output results/v019` to reconstruct the evidence export. These replay commands reproduce saved decisions, not a new language-model sample. Final rendering is `python scripts/render_navigation_v019_pair.py --final-authorized --duration 74`.\n\n'
        'Primary files: `docs/V019_FORK_PROTOCOL.md`, `docs/V019_DESIGN_REVIEW.md`, `experiments/navigation_v019_fork_freeze.json`, `runs/v019/actor_launches.json`, `results/v019/navigation-v0.19-evidence.json`, `results/v019/navigation-v0.19-contexts.csv`, and `results/v019/paired-replay/`. The complete v0.18 archive contents remain preserved; replaced root documents have byte-identical copies under `docs/V018_ROOT_*`.',
    ]
    findings = '\n\n'.join(sections) + '\n'
    (ROOT / 'FINDINGS-v0.19.md').write_text(findings)
    preserve_prior_roots()
    (ROOT / 'FINDINGS.md').write_text(findings)
    validation = {'release':'v0.19','source_freeze':frozen,'prelive':load('validation/v019-prelive.json'),
                  'navigation_gate_tests':398,'final_collector_guard_tests':1,'cohort':summary,
                  'all_energy_ledgers_balance':True,'all_native_replays_match':True,
                  'no_outcome_dependent_replacements':True,'renderer_manifest':render,
                  'renderer_verification':render_verification,
                  'evidence_file_sha256':sha(ROOT/'results/v019/navigation-v0.19-evidence.json'),
                  'launch_ledger_sha256':sha(ROOT/'runs/v019/actor_launches.json')}
    (ROOT / 'VALIDATION.json').write_text(json.dumps(validation,indent=2)+'\n')
    readme = ('# Anticipatory agents v0.19\n\nAn engineered fork study of evidence-sensitive route choice: '
              + str(summary['evidence_aligned_first_attempts']) + '/12 first choices follow the historically stronger cue. '
              + outcomes + '.\n\nRead `FINDINGS-v0.19.md` for the complete result and limitations. '
              'The paired film is `results/v019/paired-replay/navigation-v0.19-paired-replay.mp4`. '
              'The self-contained report is `reports/anticipatory-agents-v0.19-report.html`.\n\n'
              'The study contains twelve fresh controller contexts across four engineered worlds, twenty public/privileged '
              'deterministic baseline traces, frozen prospective measures, all response attempts and exact native replays. '
              'It tests a fork choice on supplied geometry after scripted observations, not unknown-map construction or calibration.\n\n'
              'Verify with `python -m studies.navigation_v019 verify`. See the findings for replay and rendering commands. '
              'The historical v0.18 release is preserved, including its replaced root documents under `docs/V018_ROOT_*`.\n')
    (ROOT / 'README-v0.19.md').write_text(readme)
    (ROOT / 'README.md').write_text(readme)
    compact = {'release':'v0.19','summary':summary,'cells':data['by_cell'],'contexts':rows,
               'paired_contexts':[run['session'] for run in pair], 'first_moves_before_sensing':first_before,
               'first_recovery_losses_before_sensing':losses_before,'source_freeze':frozen,
               'post_hoc_first_projection_timing':dict(projection_timing),
               'baseline_totals':baseline['totals'],'scope':data['scope']}
    (ROOT/'results/v019/navigation-v0.19-release-summary.json').write_text(json.dumps(compact,indent=2)+'\n')
    report_dir=ROOT/'reports';report_dir.mkdir(exist_ok=True)
    article=report_html(findings)
    movie=ROOT/'results/v019/paired-replay/navigation-v0.19-paired-replay.mp4'
    poster=ROOT/'results/v019/paired-replay/navigation-v0.19-paired-replay-poster.png'
    player='<video controls preload="metadata" playsinline poster="data:image/png;base64,'+base64.b64encode(poster.read_bytes()).decode()+'"><source type="video/mp4" src="data:video/mp4;base64,'+base64.b64encode(movie.read_bytes()).decode()+'">Recorded paired replay; your browser does not support this player.</video>'
    document='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Anticipatory agents v0.19 — fork study</title><style>body{margin:0;background:#0b1522;color:#edf4fa;font:16px/1.65 system-ui,sans-serif}main{max-width:1120px;margin:auto;padding:32px 24px 80px}h1{font-size:clamp(28px,4vw,44px);line-height:1.15}h2{margin-top:2.2em;color:#8de0ed}p,li{max-width:90ch}video{display:block;width:100%;height:auto;margin:24px 0;background:#091321}table{border-collapse:collapse;width:100%;font-size:14px;margin:24px 0}th,td{padding:10px 12px;border-bottom:1px solid #304357;text-align:left;vertical-align:top}th{color:#8de0ed}code{font:0.88em ui-monospace,monospace;overflow-wrap:anywhere;color:#f4d28f}a{color:#8de0ed}.table-wrap{overflow-x:auto}strong{color:#fff}@media(max-width:600px){main{padding:20px 14px 48px}th,td{padding:8px}table{font-size:13px}}</style></head><body><main>'+player+article+'</main></body></html>'
    document=document.replace('<table>','<div class="table-wrap"><table>').replace('</table>','</table></div>')
    report=report_dir/'anticipatory-agents-v0.19-report.html';report.write_text(document)
    require_freeze()
    print(json.dumps({'findings':'FINDINGS-v0.19.md','report':str(report),'report_bytes':report.stat().st_size,
                      'summary':summary,'all_twelve_retained':True},indent=2))


if __name__ == '__main__':
    main()
