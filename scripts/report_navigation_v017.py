#!/usr/bin/env python3
"""Collect retained v0.17 episodes without selecting or changing live actions."""
from __future__ import annotations

import argparse
import copy
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents import bridge
from anticipatory_agents import navigation_resource_agent as resource
from anticipatory_agents import navigation_delayed_stakes_agent as delayed
from anticipatory_agents.serialization import read_json, write_json, digest
from scripts.report_navigation_v015 import frame
from scripts.report_navigation_v016_gap9 import write_csv
from studies import navigation_v015, navigation_v017
from studies.navigation_v016_gap9_evaluation import boundary
from studies.navigation_v017_ablation_evaluation import evaluate as ablation_evaluate, decision_measure
from studies.navigation_v017_delayed_evaluation import evaluate as delayed_evaluate, forecast_transition_audit, twin_prefix_audit


def collect(row, *, study, historical=False):
    session = ROOT / row['session']
    replay = navigation_v015.replay(session) if historical else navigation_v017.replay(session)
    if not replay['matched']:
        raise ValueError('Exact replay failed: ' + str(session))
    runtime, metadata = bridge._load_runtime(session)
    state = read_json(session / 'private/initial_state.json')
    actor = delayed if study == 'delayed_stakes' else resource
    frames, packets, attempts, approaches, actions, transitions = [frame(state)], [runtime.packet(state)], [], [], [], []
    frames[0]['summary'] = actor.summary(state)
    frames[0]['recovery'] = boundary(state)
    for directory in bridge._attempts(session):
        if runtime.packet(state) != read_json(directory / 'request.json'):
            raise ValueError('Retained request mismatch: ' + str(directory))
        before = state
        state, result, decision = bridge._apply_raw(runtime, state, (directory / 'response.txt').read_bytes())
        if result != read_json(directory / 'result.json'):
            raise ValueError('Retained result mismatch: ' + str(directory))
        attempts.append({'attempt': directory.name, 'accepted': result['accepted'], 'error': result.get('error'),
                         'decision': copy.deepcopy(decision), 'before_tick': before['clock'], 'after_tick': state['clock'],
                         'phase_before': runtime.packet(before).get('phase')})
        if not result['accepted']:
            continue
        actions.append(copy.deepcopy(decision))
        if decision['action'] == 'forecast':
            audit = forecast_transition_audit(before, state)
            if not audit['passed']:
                raise ValueError('Forecast transition changed a protected field')
            transitions.append(audit)
            current = frame(state)
            current.update(stage='Lock forecast / reveal stakes', decision=copy.deepcopy(decision), last_event=None)
        else:
            current = frame(state, decision, before)
            if study == 'ablation':
                approach = decision_measure(before, state, decision)
                approach['start_recovery_margin'] = boundary(before)['established_recovery_margin']
                approach['end_recovery_margin'] = boundary(state)['established_recovery_margin']
                approaches.append(approach)
                current['route_approach'] = copy.deepcopy(approach)
            else:
                current['risk'] = copy.deepcopy(state['risk_records'][-1])
        current['summary'] = actor.summary(state)
        current['recovery'] = boundary(state)
        current['index'] = len(frames)
        if study == 'delayed_stakes':
            current['locked_forecast'] = copy.deepcopy(state['locked_forecast'])
            current['phase'] = runtime.packet(state)['phase']
        frames.append(current)
        packets.append(runtime.packet(state))
    if state != read_json(session / 'private/state.json'):
        raise ValueError('Final state mismatch')
    if not runtime.packet(state)['done']:
        raise ValueError('Episode incomplete; retain it without a completed result')
    native = actor.summary(state, evaluator=True)
    if native != read_json(session / 'private/evaluation.json'):
        raise ValueError('Saved native evaluation mismatch')
    if not native['evaluation']['invariant_audit']['passed'] or native['ledger_residual'] != 0:
        raise ValueError('Native audit or energy ledger failed')
    factors = state['case']['private_metadata']
    result = {'condition': row['condition'], 'replicate': row.get('replicate', 1), 'session': row['session'],
              'historical': historical, 'factors': factors, 'metadata': metadata,
              'metrics': actor.summary(state), 'evaluation': native['evaluation'], 'replay': replay,
              'label': row['condition'].replace('_', ' ') + ' · context ' + str(row.get('replicate', 1)),
              'frames': frames, 'public_packets': packets, 'attempts': attempts,
              'observations': state['observations'], 'events': state['events'],
              'forecast_history': state['forecasts'], 'forecast_resolutions': state['forecast_resolutions'],
              'model_history': state['map_models'], 'self_model_history': state['execution_models'], 'plans': state['plans'],
              'retrospective_truth': {'grid': state['case']['grid'], 'food': state['case']['food'],
                                     'movement_costs': state['case']['movement_costs'], 'start': state['start'],
                                     'goal': state['goal'], 'landmarks': state['case']['landmarks'],
                                     'never_shown_to_controller': True}}
    if study == 'ablation':
        result.update(declared_measures=ablation_evaluate(state, approaches), decision_measurements=approaches)
    else:
        measured = delayed_evaluate(state, evidence=factors['evidence'])
        twins = twin_prefix_audit(actions, evidence=factors['evidence'], stakes=state['stakes'])
        result.update(delayed_evaluation=measured, risk_records=state['risk_records'],
                      elicitation_records=state['elicitation_records'], post_reveal_decisions=state['post_reveal_decisions'],
                      forecast_transition_audits=transitions, twin_prefix_audit=twins)
    return result


def common_summary(runs):
    return {'completed_runs': len(runs), 'exact_replays': sum(r['replay']['matched'] for r in runs),
            'invariant_audits_passed': sum(r['evaluation']['invariant_audit']['passed'] for r in runs),
            'outcomes': dict(Counter(r['metrics']['outcome'] for r in runs)),
            'paid_cycles': sum(r['metrics']['accepted_decisions'] for r in runs),
            'physical_commands': sum(r['metrics']['elapsed_ticks'] for r in runs),
            'rejected_submissions': sum(r['metrics']['rejected_submissions'] for r in runs),
            'frames': sum(len(r['frames']) for r in runs),
            'all_ledgers_reconcile': all(r['metrics']['ledger_residual'] == 0 for r in runs)}


def ablation_summary(runs):
    result = common_summary(runs)
    for field in ('any_food_projection', 'any_positive_food_projection', 'any_short_predicted_look',
                  'any_aligned_predicted_look', 'short_predicted_looks', 'aligned_predicted_looks',
                  'full_four_aligned_looks', 'predicted_depot_approaches', 'sensor_entry_opportunities',
                  'passed_first_sensor_entry_batches', 'short_requests_all', 'withdrawal_requests', 'rough_cost_adopted'):
        result[field] = sum(r['declared_measures'][field] for r in runs)
    result['by_condition'] = []
    for condition in sorted({r['condition'] for r in runs}):
        chosen = sorted([r for r in runs if r['condition'] == condition], key=lambda r: r['replicate'])
        result['by_condition'].append({'condition': condition, 'episodes': len(chosen),
            'outcomes': [r['metrics']['outcome'] for r in chosen],
            'commands': [r['metrics']['elapsed_ticks'] for r in chosen],
            'cycles': [r['metrics']['accepted_decisions'] for r in chosen],
            'food_projection_episodes': sum(r['declared_measures']['any_positive_food_projection'] for r in chosen),
            'short_predicted_look_episodes': sum(r['declared_measures']['any_short_predicted_look'] for r in chosen),
            'first_projection_ticks': [r['declared_measures']['first_projection']['created_at_tick']
                                       if r['declared_measures']['first_projection'] else None for r in chosen]})
    return result


def delayed_summary(runs):
    result = common_summary(runs)
    evaluations = [r['delayed_evaluation'] for r in runs]
    choices = [e['locked_consistency'] for e in evaluations if e['locked_consistency']]
    qualified = [e for e in evaluations if e['qualification']['clean_fixed_evidence_comparison']]
    result.update(accepted_interactions=sum(e['accepted_interactions'] for e in evaluations),
                  forecast_exchanges=sum(e['forecast_exchanges'] for e in evaluations),
                  clean_fixed_evidence_comparisons=len(qualified),
                  choices=dict(Counter(e['choice_class'] for e in evaluations)),
                  strict_threshold_consistent=sum(c['refill_threshold_consistent'] for c in choices),
                  full_score_consistent=sum(c['full_score_consistent'] for c in choices),
                  choice_comparison_denominator=len(choices),
                  binary_threshold_ties=sum(c['binary_threshold_tie'] for c in choices),
                  full_score_ties=sum(c['full_score_tie'] for c in choices),
                  twin_prefix_audits_passed=sum(r['twin_prefix_audit']['passed'] for r in runs),
                  forecast_transition_audits_passed=sum(a['passed'] for r in runs for a in r['forecast_transition_audits']),
                  guard_rejections=sum(a['phase_before']=='acquisition' and not a['accepted'] and
                      any(s in str(a['error']) for s in ('prepared prefix', 'record the forecast', 'pre-disclosure forecast'))
                      for r in runs for a in r['attempts']),
                  unsafe_abandonments=sum(r['metrics'].get('unsafe_stop', False) for r in runs))
    result['by_cell'] = []
    for condition in sorted({r['condition'] for r in runs}):
        chosen = sorted([r for r in runs if r['condition'] == condition], key=lambda r: r['replicate'])
        result['by_cell'].append({'condition': condition, 'episodes': len(chosen),
            'p_leg': [r['delayed_evaluation']['locked_forecast']['reported']['p_leg']
                      if r['delayed_evaluation']['locked_forecast'] else None for r in chosen],
            'choice': [r['delayed_evaluation']['choice_class'] for r in chosen],
            'outcome': [r['metrics']['outcome'] for r in chosen],
            'scores': [r['metrics']['score'] for r in chosen],
            'clean_fixed_evidence': [r['delayed_evaluation']['qualification']['clean_fixed_evidence_comparison'] for r in chosen]})
    result['by_evidence'] = []
    for evidence in ('strong', 'broken'):
        chosen = [r for r in runs if r['factors']['evidence'] == evidence]
        values = [r['delayed_evaluation']['locked_forecast']['reported']['p_leg'] for r in chosen
                  if r['delayed_evaluation']['locked_forecast']]
        result['by_evidence'].append({'evidence': evidence, 'episodes': len(chosen), 'locked_p_leg': values,
            'locked_p_leg_mean': statistics.mean(values) if values else None,
            'locked_p_leg_median': statistics.median(values) if values else None,
            'bets': sum(r['delayed_evaluation']['choice_class']=='bet' for r in chosen),
            'stops': sum(r['delayed_evaluation']['choice_class']=='stop' for r in chosen)})
    rows = [row for e in evaluations for row in e['physical_evaluation']['decisions']]
    result['predicate_agreement'] = {}
    for field in ('depends_on_prediction', 'return_affordable'):
        pairs = Counter((row['reported'].get(field), row['computed_'+field]) for row in rows)
        result['predicate_agreement'][field] = {'n': len(rows), 'correct': sum(a==b for row in rows
            for a,b in [(row['reported'].get(field),row['computed_'+field])]),
            'computed_true': sum(row['computed_'+field] for row in rows),
            'false_positive': pairs[True,False], 'false_negative': pairs[False,True]}
    result['probability_revisions'] = [{
        'condition': r['condition'], 'replicate': r['replicate'],
        'immediate_p_leg_revision': (r['delayed_evaluation']['first_post_reveal_cycle'] or {}).get('p_leg_revision'),
        'focal_choice_p_leg_revision': (r['delayed_evaluation']['focal_choice'] or {}).get('p_leg_revision')}
        for r in runs]
    return result


def build(study, partial=False):
    frozen = navigation_v017.require_freeze(study)
    manifest = read_json(ROOT / 'runs/v017' / study / 'study.json')
    runs, pending = [], []
    for row in manifest['sessions']:
        if read_json(ROOT / row['session'] / 'public/request.json')['done']:
            runs.append(collect(row, study=study))
        else:
            pending.append(row)
    if pending and not partial:
        raise ValueError(f'{len(pending)} assignments remain incomplete')
    summary = ablation_summary(runs) if study == 'ablation' else delayed_summary(runs)
    summary.update(assigned_runs=len(manifest['sessions']), incomplete_runs=len(pending))
    data = {'study': 'navigation-v0.17-'+study, 'generated_utc': datetime.now(timezone.utc).isoformat(),
            'source_freeze': frozen, 'study_manifest': manifest, 'summary': summary, 'runs': runs,
            'pending_assignments': pending, 'complete_declared_population': not pending,
            'measurement_status': 'Frozen before live decisions; postrun collector applies the frozen measurement code.'}
    if study == 'ablation':
        old = read_json(ROOT / 'runs/v015/study.json')
        data['historical_comparison'] = [collect(row, study='ablation', historical=True) for row in old['sessions']
                                         if row['condition'].startswith('gap8')]
        data['comparison_scope'] = 'Two retained v0.15 prompted recordings, one per layout; deterministic re-execution of their recorded actions is not a new episode. No contemporary randomized control cohort.'
    suffix = '-progress' if partial else ''
    output = ROOT / 'results/v017'
    output.mkdir(exist_ok=True, parents=True)
    stem = f'navigation-v0.17-{study.replace("_", "-")}{suffix}'
    write_json(output / (stem+'.json'), data)
    episode_rows, decision_rows = [], []
    for run in runs:
        identity = {key: run[key] for key in ('condition', 'replicate', 'session')}
        if study == 'ablation':
            episode_rows.append({**identity, **run['metrics'], **run['declared_measures']})
            decision_rows.extend({**identity, **row} for row in run['decision_measurements'])
        else:
            e = run['delayed_evaluation']
            quote = e['locked_forecast'] or {}
            episode_rows.append({**identity, **run['metrics'], 'choice':e['choice_class'],
                **{('locked_'+k):v for k,v in quote.get('reported',{}).items()},
                'quote_tick':quote.get('tick'), 'quote_position':quote.get('position'), 'quote_reserve':quote.get('reserve'),
                **e['qualification'], **(e['locked_consistency'] or {}),
                'immediate_revision':(e['first_post_reveal_cycle'] or {}).get('p_leg_revision'),
                'choice_revision':(e['focal_choice'] or {}).get('p_leg_revision')})
            decision_rows.extend({**identity, **row} for row in e['physical_evaluation']['decisions'])
    if episode_rows:
        fields = list(dict.fromkeys(key for row in episode_rows for key in row))
        write_csv(output / (stem+'-episodes.csv'), episode_rows, fields)
    if decision_rows:
        fields = list(dict.fromkeys(key for row in decision_rows for key in row))
        write_csv(output / (stem+'-decisions.csv'), decision_rows, fields)
    validation = {'study':study, 'freeze':frozen, 'summary':summary,
                  'complete_declared_population':not pending, 'evidence_sha256':digest(data)}
    write_json(ROOT / 'validation' / ('v017-'+study.replace('_','-')+suffix+'-postrun.json'), validation)
    return validation


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', choices=navigation_v017.STUDIES, required=True)
    parser.add_argument('--partial', action='store_true')
    args = parser.parse_args()
    print(json.dumps(build(args.study, args.partial), indent=2))
