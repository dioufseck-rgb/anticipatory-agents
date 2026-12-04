"""Self-contained release report; all data come from retained native records."""
from __future__ import annotations

import ast
import base64
import html
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_navigation_v015_report import render_markdown
from scripts.build_navigation_v016_inline import compact


def read(name):
    return json.loads((ROOT / "results/v016" / name).read_text())


def table(headers, rows):
    return ('<div class="table-responsive"><table><thead><tr>'
            + ''.join('<th scope="col">' + html.escape(str(v)) + '</th>' for v in headers)
            + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join('<td>' + html.escape(str(v)) + '</td>' for v in row) + '</tr>' for row in rows)
            + '</tbody></table></div>')


def detail(title, body):
    return '<details><summary>' + html.escape(title) + '</summary>' + body + '</details>'


def source(name):
    return '<pre><code>' + html.escape((ROOT / name).read_text()) + '</code></pre>'


def build():
    stakes = read('navigation-v0.16-stakes.json')
    gap = read('navigation-v0.16-gap9.json')
    sweep = read('navigation-v0.16-fee-gap.json')
    projectors = read('navigation-v0.16-projectors.json')
    baselines = read('navigation-v0.16-stakes-baselines.json')
    audit = read('navigation-v0.16-short-batch-audit.json')
    prior = json.loads((ROOT / 'results/v015/navigation-v0.15-evidence.json').read_text())
    if not stakes['complete_population'] or stakes['summary']['exact_replays'] != 30:
        raise ValueError('All thirty registered stakes episodes must replay exactly')
    assert gap['summary']['exact_replays'] == 6
    assert len(sweep['rows']) == 672 and len(projectors['rows']) == 32 and len(baselines['rows']) == 110

    runs = [compact(r, 'stakes') for r in stakes['runs']]
    runs.sort(key=lambda r: (r['condition'], r['replicate']))
    runs += [compact(r, 'gap9') for r in gap['runs']]
    runs += [compact(r, 'prior') for r in prior['runs']]
    replay = (ROOT / 'scripts/templates/navigation-v016-inline.html').read_text().replace(
        '__RESOURCE_DATA__', json.dumps(runs, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c'))

    # Reuse the already delivered standalone stylesheet, without altering its source.
    tree = ast.parse((ROOT / 'scripts/build_navigation_v015_report.py').read_text())
    css = next(ast.literal_eval(node.value) for node in ast.walk(tree)
               if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'css' for t in node.targets))
    css += '\npre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.5}details{margin:18px 0}details>summary{padding:8px 0}figcaption{color:var(--muted-foreground);font-size:14px}nav{display:flex;gap:12px 24px;flex-wrap:wrap;margin:22px 0}.form-label{min-width:0}.form-select{width:100%}.report-note{max-width:900px}#resource-replay-v016{font-size:14px;max-width:1000px;margin:18px 0 30px}.text-muted{color:var(--muted-foreground)}\n'
    figures = []
    for name, title, caption in [
        ('fee-gap', 'Where anticipation changes the outcome',
         'All 96 grid cells from 672 deterministic rollouts. P and ! are the prespecified separating region. The boundary is discrete; no curve has been fitted.'),
        ('regime-bounds', 'Can observation arrive before retreat becomes unaffordable?',
         'Construction calculation from a fully refilled introductory depot under four-command travel, with energy in units. These are design certificates, not average live trajectories. Actual live boundaries depend on previous fees and batching.'),
        ('stakes-choices', 'Recorded beliefs and choices at the focal decision',
         'All 24 Regime B episodes. Each point is a separately recorded fresh context. Symbols identify the choice; the dashed threshold is 0.50 for S=1 and 0.90 for S=9. These probabilities are self-reports, not established calibration.')]:
        image = ROOT / f'results/v016/navigation-v0.16-{name}.png'
        uri = 'data:image/png;base64,' + base64.b64encode(image.read_bytes()).decode()
        figures.append('<figure><h3>' + title + '</h3><img src="' + uri + '" alt="' + html.escape(title) + '"><figcaption>' + html.escape(caption) + '</figcaption></figure>')

    stakes_rows = []
    decision_details = []
    for run in sorted(stakes['runs'], key=lambda r: (r['condition'], r['replicate'])):
        m, e = run['metrics'], run['stakes_evaluation']
        choice = e['choice'] or {}
        stakes_rows.append([run['label'], m['outcome'], m['score'], m['elapsed_ticks'], m['accepted_decisions'],
                           e['choice_class'], choice.get('p_leg', '—'), choice.get('expected_score_if_bet', '—'),
                           e['regime_A_look']['safe_first_look'] if run['factors']['regime'] == 'A' else '—'])
        attempts = []
        for attempt in run['attempts']:
            d = attempt['decision'] or {}
            attempts.append({'attempt': attempt['attempt'], 'accepted': attempt['accepted'],
                             'before_tick': attempt['before_tick'], 'after_tick': attempt['after_tick'], 'decision': d})
        decision_details.append(detail(run['label'] + ' · ' + m['outcome'],
                                       '<pre><code>' + html.escape(json.dumps(attempts, indent=2)) + '</code></pre>'))

    gap_rows = [[r['condition'], r['replicate'], r['metrics']['outcome'], r['metrics']['elapsed_ticks'],
                 r['metrics']['accepted_decisions'], r['metrics']['energy'] / 100] for r in gap['runs']]
    audit_rows = [[r['episode'], r['decision_index'], r['tick'], r['position'], r['reserve'] / 100,
                  r['requested_commands'], r['distance_manhattan'],
                  None if r['established_recovery_margin_at_start'] is None else r['established_recovery_margin_at_start'] / 100,
                  r['reason_class'], r['supporting_phrase']] for r in audit['decisions']]
    projector_rows = [[r['gap'], 'exception' if r['exception'] else 'regular', r['policy'], r['expected_outcome'],
                       r['outcome'], r['expected_outcome_matched'], r['elapsed_ticks'], r['accepted_decisions']]
                      for r in projectors['rows']]
    sweep_rows = [[r['decision_fee'] / 100, r['gap'], 'exception' if r['exception'] else 'regular', r['policy'],
                  r['outcome'], r['elapsed_ticks'], r['accepted_decisions'], r['energy'] / 100] for r in sweep['rows']]
    baseline_rows = [[r['regime'], r['evidence'], r['stakes'], 'dead end' if r['dead_end'] else 'regular', r['policy'],
                     r['outcome'], r['score'], r['elapsed_ticks'], r['accepted_decisions']] for r in baselines['rows']]
    appendix = ''.join([
        detail('All 37 v0.15 decisions · post hoc descriptive audit', table(
            ['Episode', 'Decision', 'Tick', 'Position', 'Reserve', 'Requested', 'Distance to untested depot', 'Established recovery margin', 'Reason class', 'Contemporaneous phrase'], audit_rows)),
        detail('All 32 projector ladder predictions and outcomes', table(
            ['Gap', 'Layout', 'Policy', 'Preregistered outcome', 'Observed outcome', 'Matched', 'Commands', 'Cycles'], projector_rows)),
        detail('All six gap 9 live episodes', table(['Condition', 'Replicate', 'Outcome', 'Commands', 'Cycles', 'Final reserve'], gap_rows)),
        detail('All 30 stakes episodes', table(
            ['Episode', 'Outcome', 'Score', 'Commands', 'Cycles', 'Focal choice', 'p_leg', 'Expected bet score', 'Safe first look (A)'], stakes_rows)),
        detail('Every stakes decision · submitted JSON, rationales and forecasts', ''.join(decision_details)),
        detail('All 672 fee-by-gap rollouts', table(['Fee', 'Gap', 'Layout', 'Policy', 'Outcome', 'Commands', 'Cycles', 'Final reserve'], sweep_rows)),
        detail('All 110 controls on the new scored worlds', table(
            ['Regime', 'Evidence', 'S', 'Truth', 'Policy', 'Outcome', 'Score', 'Commands', 'Cycles'], baseline_rows)),
    ])
    protocols = ''.join(detail(title, source(path)) for title, path in [
        ('Short-batch audit: coding, definitions and full evidence', 'docs/V016_SHORT_BATCH_AUDIT.md'),
        ('Deterministic preregistration and predictions', 'docs/V016_DETERMINISTIC_PREDICTIONS.md'),
        ('Gap 9 prospective protocol', 'docs/V016_GAP9_PROTOCOL.md'),
        ('Stakes prospective protocol', 'docs/V016_STAKES_PROTOCOL.md'),
        ('Stakes world construction and feasibility proofs', 'docs/V016_STAKES_DESIGN.md'),
        ('Stakes public controller instructions', 'docs/V016_STAKES_CONTROLLER.txt'),
        ('Stakes independent prelive review', 'docs/V016_STAKES_PRELIVE_REVIEW.md'),
        ('Independent postrun review', 'docs/V016_POSTRUN_REVIEW.md'),
    ])
    freezes = ''.join(detail(name, source('experiments/' + name)) for name in [
        'navigation_v016_deterministic_freeze.json', 'navigation_v016_gap9_freeze.json', 'navigation_v016_stakes_freeze.json'])
    findings = render_markdown((ROOT / 'FINDINGS-v0.16.md').read_text())
    total_decisions = gap['summary']['accepted_decisions'] + stakes['summary']['accepted_decisions']
    document = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>Anticipatory agents v0.16 — anticipation, observation and consequential bets</title><style>' + css + '</style></head><body><main>'
                '<header><h1>Anticipatory agents · v0.16</h1><p class="intro">3 December 2026 · 36 new live episodes · '
                + str(total_decisions) + ' new live decisions · 814 primary deterministic rollouts · all registered episodes retained</p></header>'
                '<nav aria-label="Report sections"><a href="#findings">Findings</a><a href="#replay">Evolving maps</a><a href="#figures">Figures</a>'
                '<a href="#records">Complete result tables</a><a href="#protocols">Frozen protocols</a></nav>'
                '<section id="findings">' + findings + '</section>'
                '<section id="replay"><h2>Evolving maps across all 40 retained live episodes</h2>'
                '<p class="report-note">This view shows the controller’s explicit owned food map, raw sensor receipts awaiting integration, projections, refutations, route and reserve. '
                'It does not expose private language-model activations. Geometry is supplied; food claims are constructed through experience. '
                'The first 30 episodes are the stakes study, followed by six gap 9 episodes and four preserved v0.15 episodes. '
                'The probability display is the next recorded decision from the selected boundary; it is not a forecast retroactively attached to the preceding action. '
                'The optional hidden-truth overlay is retrospective and was never shown to the controller. All control boundaries are included.</p>' + replay + '</section>'
                '<section id="figures"><h2>Study figures</h2>' + ''.join(figures) + '</section>'
                '<section id="records"><h2>Complete result tables and decisions</h2><p>Internal energy values are integer hundredths; tables displaying reserve or fees use energy units. '
                'All exact native states, intermediate receipts, certificates, models and replays are retained in the accompanying source archive.</p>' + appendix + '</section>'
                '<section id="protocols"><h2>Prospective protocols and source freezes</h2>' + protocols + freezes + '</section>'
                '</main></body></html>')
    target = ROOT / 'results/v016/navigation-v0.16-report.html'
    target.write_text(document)
    return {'path': str(target), 'bytes': target.stat().st_size, 'live_runs': 40,
            'frames': sum(len(r['frames']) for r in runs), 'new_live_decisions': total_decisions,
            'audit_rows': len(audit_rows), 'projector_rows': len(projector_rows), 'sweep_rows': len(sweep_rows),
            'stakes_control_rows': len(baseline_rows), 'external_requests': 0}


if __name__ == '__main__':
    print(json.dumps(build(), indent=2))
