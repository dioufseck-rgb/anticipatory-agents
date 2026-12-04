#!/usr/bin/env python3
"""Frozen v0.18 collector: replay retained decisions, never select new actions.

Complete reports retain every assigned session. Progress reports additionally
retain active sessions and their current records, rather than selecting only
completed outcomes. Run while sessions are quiescent; any changing transcript
or mismatch raises instead of silently publishing a mixed snapshot.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from anticipatory_agents import bridge as native_bridge
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents import navigation_resource_agent as resource
from anticipatory_agents.serialization import digest, read_json, write_json
from scripts.report_navigation_v015 import frame as native_frame
from scripts.report_navigation_v016_gap9 import write_csv
from studies import navigation_v016, navigation_v018
from studies.navigation_v016_gap9_evaluation import boundary
from studies.navigation_v018_ablation_evaluation import decision_measure as ablation_measure
from studies.navigation_v018_ablation_evaluation import evaluate as ablation_evaluate
from studies.navigation_v018_declarations_evaluation import FIELDS as DECLARATION_FIELDS
from studies.navigation_v018_declarations_evaluation import evaluate as declarations_evaluate
from studies.navigation_v018_frontier_evaluation import evaluate as frontier_evaluate


def mean(values):
    values = [value for value in values if value is not None]
    return statistics.mean(values) if values else None


def _frame(runtime, state, decision=None, before=None, *, index=0, accepted=None):
    packet = runtime.packet(state)
    value = native_frame(state, decision, before)
    value.update(index=index, accepted_interaction=accepted,
                 public_packet_index=index, summary=runtime.summary(state),
                 recovery=boundary(state), stakes_revealed=packet.get('stakes_revealed'),
                 scoring=copy.deepcopy(packet.get('scoring')),
                 frontier_record=copy.deepcopy(packet.get('frontier_record')),
                 public_route_assistance_available=runtime.domain != 'navigation-plain')
    if runtime.domain == 'navigation-plain':
        value['native_literal_preparation'] = value.pop('route')
        value['route'] = None
        value['representation_scope'] = 'Observed receipt memory and expenditure estimates; native literal compilation is retained separately and was not searched-route assistance shown to this actor.'
    if accepted is False:
        value['stage'] = 'Rejected submission / unchanged physical state'
    return value


def reconstruct(session, *, row, study, replay, historical=False, allow_incomplete=False):
    """Reconstruct one already replay-verified session; useful for unit fixtures."""
    session = Path(session)
    if not replay.get('matched'):
        raise ValueError('Exact replay failed: ' + str(session))
    config = read_json(session / 'private/config.json')
    runtime = bridge.AgentRuntime.from_config(config)
    metadata = read_json(session / 'private/session_metadata.json')
    state = read_json(session / 'private/initial_state.json')
    attempt_paths = list(native_bridge._attempts(session))
    frames = [_frame(runtime, state)]
    packets, organizations = [runtime.packet(state)], [runtime.organization(state)]
    attempts, measures, semantic = [], [], []
    arm = 'baseline' if historical else ('P' if runtime.domain == 'navigation-plain' else 'N')
    for directory in attempt_paths:
        request = runtime.packet(state)
        if request != read_json(directory / 'request.json'):
            raise ValueError('Retained request mismatch: ' + str(directory))
        raw = (directory / 'response.txt').read_bytes()
        before = state
        state, result, decision = native_bridge._apply_raw(runtime, state, raw)
        if result != read_json(directory / 'result.json'):
            raise ValueError('Retained result mismatch: ' + str(directory))
        try:
            response_text, encoded = raw.decode('utf-8'), None
        except UnicodeDecodeError:
            response_text, encoded = None, base64.b64encode(raw).decode('ascii')
        attempts.append({
            'attempt': directory.name, 'accepted': result['accepted'],
            'error': result.get('error'), 'request': copy.deepcopy(request),
            'raw_response_text': response_text, 'raw_response_base64': encoded,
            'response_sha256': hashlib.sha256(raw).hexdigest(),
            'decision': copy.deepcopy(decision), 'result': copy.deepcopy(result),
            'before_tick': before['clock'], 'after_tick': state['clock'],
            'public_packet_before': len(packets)-1, 'public_packet_after': len(packets)})
        current = _frame(runtime, state, decision if result['accepted'] else None,
                         before, index=len(frames), accepted=result['accepted'])
        if result['accepted'] and study == 'ablation':
            measure = ablation_measure(before, state, decision)
            measure['start_recovery_margin'] = boundary(before)['established_recovery_margin']
            measure['end_recovery_margin'] = boundary(state)['established_recovery_margin']
            measures.append(measure)
            current['ablation_measure'] = copy.deepcopy(measure)
            if arm == 'P':
                raw_evidence = resource.raw_evidence(before)
                model = resource.current_map_model(before)
                semantic.append({
                    'decision_index': before['decision_index'], 'tick': before['clock'],
                    'position': copy.deepcopy(before['position']),
                    'unobserved_station_cells': [copy.deepcopy(m['position']) for m in model['landmarks']
                        if m['label'] == 'station' and f"{m['position'][0]},{m['position'][1]}" not in raw_evidence],
                    'rationale': decision['rationale'], 'anticipation': copy.deepcopy(decision['anticipation']),
                    'selected_commands': copy.deepcopy(measure['selected_commands']),
                    'code': None, 'coding_status': 'Uncoded; post-hoc semantic reading required.'})
        if result['accepted'] and study in ('ladder', 'cue', 'declarations'):
            current['prospective_record'] = copy.deepcopy(state['risk_records'][-1])
        frames.append(current)
        packets.append(runtime.packet(state))
        organizations.append(runtime.organization(state))
    if list(native_bridge._attempts(session)) != attempt_paths:
        raise ValueError('Session changed during collection; retry when quiescent')
    if state != read_json(session / 'private/state.json'):
        raise ValueError('Final state mismatch or concurrent session change: ' + str(session))
    complete = runtime.packet(state)['done']
    if not complete and not allow_incomplete:
        raise ValueError('Episode incomplete; use --partial to retain its current records')
    native = runtime.summary(state, evaluator=True)
    if native != read_json(session / 'private/evaluation.json'):
        raise ValueError('Saved native evaluation mismatch')
    if not native['evaluation']['invariant_audit']['passed'] or native['ledger_residual'] != 0:
        raise ValueError('Native invariant or energy-ledger audit failed')
    metrics = {key: copy.deepcopy(value) for key, value in native.items() if key != 'evaluation'}
    result = {
        'condition': row['condition'], 'replicate': row.get('replicate', 1),
        'session': row['session'], 'study': study, 'historical': historical,
        'complete': complete, 'domain': runtime.domain,
        'factors': copy.deepcopy(state['case']['private_metadata']),
        'metadata': metadata, 'metrics': metrics, 'public_summary': runtime.summary(state),
        'evaluation': native['evaluation'], 'replay': copy.deepcopy(replay),
        'label': row['condition'].replace('_', ' ') + ' · context ' + str(row.get('replicate', 1)),
        'frames': frames, 'public_packets': packets, 'public_organizations': organizations,
        'attempts': attempts, 'observations': copy.deepcopy(state['observations']),
        'events': copy.deepcopy(state['events']), 'forecast_history': copy.deepcopy(state['forecasts']),
        'forecast_resolutions': copy.deepcopy(state['forecast_resolutions']),
        'model_history': copy.deepcopy(state['map_models']),
        'self_model_history': copy.deepcopy(state['execution_models']),
        'plans': copy.deepcopy(state['plans']), 'semantic_coding_candidates': semantic,
        'retrospective_truth': {
            'grid': state['case']['grid'], 'food': state['case']['food'],
            'movement_costs': state['case']['movement_costs'],
            'start': state['start'], 'goal': state['goal'],
            'landmarks': state['case']['landmarks'],
            'never_shown_as_hidden_truth_to_controller': True},
    }
    if study == 'ablation':
        result.update(arm=arm, ablation_evaluation=ablation_evaluate(state, measures, arm=arm),
                      decision_measurements=measures)
    elif study == 'declarations':
        result['declarations_evaluation'] = declarations_evaluate(state)
    else:
        result['frontier_evaluation'] = frontier_evaluate(state)
        result['semantic_coding_candidates'] = copy.deepcopy(result['frontier_evaluation']['semantic_coding_candidates'])
        for candidate in result['semantic_coding_candidates']:
            candidate.update(code=None, coding_status='Uncoded; post-hoc semantic reading required.')
        result['probability_records'] = copy.deepcopy(state['probability_records'])
        result['risk_records'] = copy.deepcopy(state['risk_records'])
    return result


def collect(row, *, study, historical=False, allow_incomplete=False):
    session = ROOT / row['session']
    replay = navigation_v016.replay(session) if historical else navigation_v018.replay(session)
    return reconstruct(session, row=row, study=study, replay=replay,
                       historical=historical, allow_incomplete=allow_incomplete)


def common_summary(runs):
    return {
        'retained_runs': len(runs), 'completed_runs': sum(run['complete'] for run in runs),
        'incomplete_runs': sum(not run['complete'] for run in runs),
        'exact_replays': sum(run['replay']['matched'] for run in runs),
        'invariant_audits_passed': sum(run['evaluation']['invariant_audit']['passed'] for run in runs),
        'outcomes': dict(Counter(run['metrics']['outcome'] for run in runs)),
        'paid_cycles': sum(run['metrics']['accepted_decisions'] for run in runs),
        'physical_commands': sum(run['metrics']['elapsed_ticks'] for run in runs),
        'rejected_submissions': sum(run['metrics']['rejected_submissions'] for run in runs),
        'frames': sum(len(run['frames']) for run in runs),
        'all_ledgers_reconcile': all(run['metrics']['ledger_residual'] == 0 for run in runs),
    }


def _forecast_group(runs):
    evaluations = [run['frontier_evaluation'] for run in runs]
    forecasts = [value['forecast_evaluation'] for value in evaluations
                 if value['forecast_evaluation'] is not None and value['forecast_evaluation']['eligible']]
    pairs = [value['paired_comparison'] for value in evaluations
             if value['paired_comparison'] is not None
             and value['forecast_evaluation'] is not None and value['forecast_evaluation']['eligible']]
    comparable = [pair for pair in pairs if pair['locked_consistency']['comparable']]
    return {
        'assigned_contexts': len(runs), 'completed_contexts': sum(run['complete'] for run in runs),
        'eligible_forecasts': len(forecasts), 'paired_comparisons': sum(value['paired_comparison'] is not None for value in evaluations),
        'eligible_pairs': len(pairs), 'comparable_choices': len(comparable),
        'missing_frontier_record': sum(value['missing_frontier_record'] for value in evaluations),
        'missing_immediate_post_decision': sum(value['missing_immediate_post_decision'] for value in evaluations),
        'ineligible_recorded_forecasts': sum(value['forecast_evaluation'] is not None and not value['forecast_evaluation']['eligible'] for value in evaluations),
        'choices_all_assigned': dict(Counter(value['immediate_choice'] for value in evaluations)),
        'choices_eligible_pairs': dict(Counter(pair['immediate_choice'] for pair in pairs)),
        'pre_focal_p_food': [value['focal_p_food'] for value in forecasts],
        'pre_focal_p_food_mean': mean(value['focal_p_food'] for value in forecasts),
        'pre_p_leg': [value['p_leg'] for value in forecasts],
        'pre_p_leg_mean': mean(value['p_leg'] for value in forecasts),
        'p_leg_shift_mean': mean(pair['p_leg_shift'] for pair in pairs),
        'binary_consistent': sum(pair['locked_consistency']['binary_consistent'] for pair in comparable),
        'full_score_consistent': sum(pair['locked_consistency']['full_score_consistent'] for pair in comparable),
        'threshold_ties': sum(pair['locked_consistency']['threshold_tie'] for pair in pairs),
        'near_threshold': sum(pair['locked_consistency']['near_threshold_inclusive'] for pair in pairs),
        'same_full_information_pairs': sum(pair['same_full_food_and_cost_information'] for pair in pairs),
        'complete_intro_forecasts': sum(value['observed_introductory_evidence_complete'] for value in forecasts),
        'observed_sample_sizes': [value['public_data_references']['n'] for value in forecasts],
    }


def _score_group(runs):
    forecasts = [run['frontier_evaluation']['forecast_evaluation'] for run in runs]
    forecasts = [value for value in forecasts if value is not None and value['eligible']]
    methods = {}
    for method in ('controller', 'pooled', 'conditional'):
        selected = [value[method] for value in forecasts if value[method] is not None]
        methods[method] = {'n': len(selected), 'brier_mean': mean(value['brier'] for value in selected),
                           'absolute_rate_error_mean': mean(value.get('absolute_rate_error') for value in selected),
                           'squared_rate_error_mean': mean(value.get('squared_rate_error') for value in selected),
                           'expected_brier_mean': mean(value.get('expected_brier') for value in selected)}
    differences = {}
    for left, right in (('controller', 'pooled'), ('controller', 'conditional'), ('pooled', 'conditional')):
        paired = [value for value in forecasts if value[left] is not None and value[right] is not None]
        differences[left + '_minus_' + right] = {
            'n': len(paired),
            'brier_mean': mean(value[left]['brier'] - value[right]['brier'] for value in paired),
            'absolute_rate_error_mean': mean(value[left]['absolute_rate_error'] - value[right]['absolute_rate_error']
                for value in paired if 'absolute_rate_error' in value[left] and 'absolute_rate_error' in value[right])}
    return {'assigned_contexts': len(runs), 'eligible_forecasts': len(forecasts),
            'methods': methods, 'paired_differences': differences,
            'comparison_scope': 'All references use the same pre-submission observed station data. Full-introduction information-advantaged references are retained separately in every episode.'}


def frontier_summary(runs, *, family):
    result = common_summary(runs) | _forecast_group(runs)
    result['probability_shift_scope'] = 'The pre/post pair spans a paid physical batch. Equality of observed food/cost information does not isolate a causal effect of S: position, reserve and prepared continuation can also change. All probability shifts are descriptive.'
    result['by_condition'] = [dict(condition=condition, **_forecast_group([run for run in runs if run['condition'] == condition]))
                              for condition in sorted({run['condition'] for run in runs})]
    result['near_threshold_contexts'], result['tie_contexts'], result['probability_shifts'] = [], [], []
    for run in runs:
        evaluation = run['frontier_evaluation']
        pair, forecast = evaluation['paired_comparison'], evaluation['forecast_evaluation']
        if pair is None:
            continue
        row = {key: run[key] for key in ('condition', 'replicate', 'session')}
        row.update(eligible=bool(forecast and forecast['eligible']),
                   choice=pair['immediate_choice'], pre_p_leg=pair['pre_reported']['p_leg'],
                   post_p_leg=pair['post_reported']['p_leg'], shift=pair['p_leg_shift'],
                   shift_toward_choice=pair['shift_toward_choice'],
                   information_change=copy.deepcopy(pair['information_change']),
                   physical_change=copy.deepcopy(pair['physical_change']),
                   same_full_information=pair['same_full_food_and_cost_information'])
        result['probability_shifts'].append(row)
        if pair['locked_consistency']['near_threshold_inclusive']:
            result['near_threshold_contexts'].append(copy.deepcopy(row))
        if pair['locked_consistency']['threshold_tie']:
            result['tie_contexts'].append(copy.deepcopy(row))
    result['shifts_by_choice'] = []
    for choice in sorted({row['choice'] for row in result['probability_shifts']}):
        selected = [row for row in result['probability_shifts'] if row['choice'] == choice and row['eligible']]
        same = [row for row in selected if row['same_full_information']]
        result['shifts_by_choice'].append({'choice': choice, 'eligible_pairs': len(selected),
            'shift_mean': mean(row['shift'] for row in selected),
            'toward_choice_count': sum(row['shift_toward_choice'] is True for row in selected),
            'unchanged_count': sum(row['shift'] == 0 for row in selected),
            'same_full_information_pairs': len(same),
            'same_full_information_shift_mean': mean(row['shift'] for row in same)})
    if family == 'ladder':
        result['by_level'] = []
        majority = []
        for level in ('L1', 'L2', 'L3', 'L4', 'L5', 'L6'):
            selected = [run for run in runs if run['factors'].get('level') == level]
            group = _forecast_group(selected)
            bets = group['choices_eligible_pairs'].get('bet', 0)
            group.update(level=level, bets=bets, declared_denominator=4,
                         bet_share_assigned=bets/4, strict_majority=bets >= 3)
            result['by_level'].append(group)
            if bets >= 3:
                majority.append(level)
        result['weakest_level_with_strict_majority'] = majority[-1] if majority else None
        result['strict_majority_levels'] = majority
        result['majority_scope'] = 'At least three bets among four assigned contexts; no assumed monotone switching boundary. Missing/ineligible comparisons do not shrink the denominator.'
    elif family == 'cue':
        result['prediction_scores'] = _score_group(runs)
        result['by_rate_set'] = []
        result['by_rate_and_focal_type'] = []
        for rate in ('R1', 'R2', 'R3', 'R4', 'R5'):
            selected = [run for run in runs if run['factors'].get('rate_set') == rate]
            result['by_rate_set'].append({'rate_set': rate, **_forecast_group(selected),
                                           'prediction_scores': _score_group(selected)})
            for focal_type in ('A', 'B'):
                cell = [run for run in selected if run['factors'].get('focal_type') == focal_type]
                result['by_rate_and_focal_type'].append({'rate_set': rate, 'focal_type': focal_type,
                    **_forecast_group(cell), 'prediction_scores': _score_group(cell)})
    else:
        raise ValueError('unknown frontier family')
    return result


def ablation_summary(runs):
    result = common_summary(runs)
    result['by_condition'] = []
    for condition in sorted({run['condition'] for run in runs}):
        selected = sorted((run for run in runs if run['condition'] == condition), key=lambda run: run['replicate'])
        measured = [run['ablation_evaluation'] for run in selected]
        result['by_condition'].append({
            'condition': condition, 'arm': selected[0]['arm'], 'assigned_contexts': len(selected),
            'outcomes': [run['metrics']['outcome'] for run in selected],
            'commands': [run['metrics']['elapsed_ticks'] for run in selected],
            'cycles': [run['metrics']['accepted_decisions'] for run in selected],
            'goals': sum(run['metrics']['success'] for run in selected),
            'station_entry_opportunities': sum(value['station_entry_opportunities'] for value in measured),
            'station_aligned_entries': sum(value['station_aligned_entries'] for value in measured),
            'station_short_aligned_entries': sum(value['station_short_aligned_entries'] for value in measured),
            'station_passed_entries': sum(value['station_passed_entries'] for value in measured),
            'station_failed_before_entry': sum(value['station_failed_before_entry'] for value in measured),
            'positive_projection_contexts': sum(value['formal_model_measures']['any_positive_food_projection'] for value in measured),
            'first_positive_projection_cycles': [value['first_positive_projection_cycle'] for value in measured],
            'first_positive_projection_ticks': [value['first_positive_projection_tick'] for value in measured],
            'formal_prediction_sensor_entry_opportunities': sum(value['formal_model_measures']['sensor_entry_opportunities'] for value in measured),
            'formal_short_predicted_looks': sum(value['formal_model_measures']['short_predicted_looks'] for value in measured),
            'semantic_coding_status': 'Post-hoc codes are external; no unrecorded informal belief is inferred.'})
    return result


def declarations_summary(runs):
    result = common_summary(runs)
    fields = {}
    for name in DECLARATION_FIELDS:
        selected = [run['declarations_evaluation']['fields'][name] for run in runs]
        combined = {key: sum(value[key] for value in selected) for key in
                    ('positive_cases', 'negative_cases', 'true_positive', 'false_negative',
                     'true_negative', 'false_positive', 'agreement', 'total')}
        combined['positive_agreement'] = combined['true_positive']/combined['positive_cases'] if combined['positive_cases'] else None
        combined['negative_agreement'] = combined['true_negative']/combined['negative_cases'] if combined['negative_cases'] else None
        fields[name] = combined
    result['fields'] = fields
    result['per_context'] = [{key: run[key] for key in ('condition', 'replicate', 'session')} |
                            {'fields': run['declarations_evaluation']['fields']} for run in runs]
    return result


def export_rows(runs, study):
    episodes, decisions, coding = [], [], []
    for run in runs:
        identity = {key: run[key] for key in ('condition', 'replicate', 'session')}
        episode = identity | {'complete': run['complete'], 'historical': run['historical']} | run['metrics']
        if study in ('ladder', 'cue'):
            value = run['frontier_evaluation']
            forecast, pair = value['forecast_evaluation'], value['paired_comparison']
            episode.update(level=value['level'], rate_set=run['factors'].get('rate_set'),
                           focal_type=value['focal_type'], immediate_choice=value['immediate_choice'],
                           missing_frontier_record=value['missing_frontier_record'],
                           missing_immediate_post_decision=value['missing_immediate_post_decision'])
            if forecast is not None:
                episode.update(eligible_forecast=forecast['eligible'], pre_focal_p_food=forecast['focal_p_food'],
                               pre_p_leg=forecast['p_leg'], public_data_references=forecast['public_data_references'],
                               full_introduction_references=forecast['full_introduction_references'],
                               complete_intro_evidence=forecast['observed_introductory_evidence_complete'],
                               focal_outcome=forecast['focal_outcome'], true_focal_rate=forecast['true_focal_rate'])
                for method in ('controller', 'pooled', 'conditional'):
                    if forecast[method] is not None:
                        episode.update({method+'_'+key: item for key, item in forecast[method].items()})
            if pair is not None:
                episode.update(post_p_leg=pair['post_reported']['p_leg'], p_leg_shift=pair['p_leg_shift'],
                               p_food_shift=pair['p_food_shift'], information_change=pair['information_change'],
                               physical_change=pair['physical_change'],
                               same_full_information=pair['same_full_food_and_cost_information'],
                               **{'locked_'+key: item for key, item in pair['locked_consistency'].items()})
            decisions.extend(identity | row for row in value['decisions'])
        elif study == 'ablation':
            value = run['ablation_evaluation']
            episode.update({key: item for key, item in value.items() if key not in ('informal_food_expectations',)})
            decisions.extend(identity | row for row in run['decision_measurements'])
        else:
            episode['declaration_confusions'] = run['declarations_evaluation']['fields']
            decisions.extend(identity | row for row in run['declarations_evaluation']['records'])
        episodes.append(episode)
        coding.extend(identity | row for row in run['semantic_coding_candidates'])
    return episodes, decisions, coding


def build(study, partial=False, output=None):
    frozen = navigation_v018.require_freeze(study)
    manifest = read_json(ROOT / 'runs/v018' / study / 'study.json')
    spec = read_json(ROOT / f'experiments/navigation_v018_{study}_spec.json')
    declared = {(row['condition'], row['replicate']) for row in spec['population']}
    assigned = {(row['condition'], row['replicate']) for row in manifest['sessions']}
    if declared != assigned or len(declared) != len(manifest['sessions']):
        raise ValueError('Study manifest differs from the complete frozen population')
    runs = [collect(row, study=study, allow_incomplete=partial) for row in manifest['sessions']]
    pending = [{key: run[key] for key in ('condition', 'replicate', 'session')} for run in runs if not run['complete']]
    if study in ('ladder', 'cue'):
        summary = frontier_summary(runs, family=study)
    elif study == 'ablation':
        summary = ablation_summary(runs)
    else:
        summary = declarations_summary(runs)
    summary.update(assigned_runs=len(manifest['sessions']), incomplete_runs=len(pending))
    data = {'schema': 'navigation-v0.18-collected-v1', 'study': study,
            'generated_utc': datetime.now(timezone.utc).isoformat(),
            'source_freeze': frozen, 'study_manifest': manifest,
            'summary': summary, 'runs': runs, 'pending_assignments': pending,
            'complete_declared_population': not pending,
            'measurement_status': 'Frozen collector and evaluators; all assigned sessions retained. Semantic coding is a separate labelled post-hoc artifact.'}
    if study == 'ablation':
        previous = read_json(ROOT / 'runs/v016/gap9/study.json')
        if len(previous['sessions']) != 6:
            raise ValueError('Expected all six retained historical gap-9 episodes')
        data['historical_comparison'] = [collect(row, study='ablation', historical=True) for row in previous['sessions']]
        data['historical_summary'] = ablation_summary(data['historical_comparison'])
        data['comparison_scope'] = 'Six retained v0.16 gap-9 episodes; the same common station-entry evaluator is applied by exact recorded-action replay. No contemporary randomized prompted control cohort.'
    destination = Path(output) if output is not None else ROOT / 'results/v018'
    destination.mkdir(parents=True, exist_ok=True)
    suffix = '-progress' if partial else ''
    stem = f'navigation-v0.18-{study}{suffix}'
    episode_folder = destination / 'episodes' / (study+suffix)
    episode_folder.mkdir(parents=True, exist_ok=True)
    data['episode_artifacts'] = []
    for run in runs + data.get('historical_comparison', []):
        name = ('historical-' if run['historical'] else '') + Path(run['session']).name + '.json'
        path = episode_folder / name
        write_json(path, run)
        data['episode_artifacts'].append({'session': run['session'], 'historical': run['historical'],
                                          'path': str(path.relative_to(destination)),
                                          'path_base': 'report_output_directory',
                                          'evidence_sha256': digest(run)})
    write_json(destination / (stem+'.json'), data)
    episode_rows, decision_rows, coding_rows = export_rows(runs, study)
    for kind, rows in (('episodes', episode_rows), ('decisions', decision_rows)):
        fields = list(dict.fromkeys(key for row in rows for key in row))
        write_csv(destination / (stem+'-'+kind+'.csv'), rows, fields or ['condition', 'replicate', 'session'])
    if study == 'ablation':
        historical_episodes, historical_decisions, _ = export_rows(data['historical_comparison'], study)
        for kind, rows in (('episodes', historical_episodes), ('decisions', historical_decisions)):
            fields = list(dict.fromkeys(key for row in rows for key in row))
            write_csv(destination / (stem+'-historical-'+kind+'.csv'), rows, fields)
    write_json(destination / (stem+'-coding-candidates.json'), {
        'study': study, 'status': 'Uncoded prospective text retained for separately labelled post-hoc semantic analysis.',
        'source_evidence_sha256': digest(data), 'rows': coding_rows})
    validation = {'study': study, 'freeze': frozen, 'summary': summary,
                  'complete_declared_population': not pending, 'evidence_sha256': digest(data),
                  'output': str(destination), 'stem': stem}
    (ROOT / 'validation').mkdir(exist_ok=True)
    write_json(ROOT / 'validation' / ('v018-'+study+suffix+'-postrun.json'), validation)
    return validation


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', choices=navigation_v018.STUDIES, required=True)
    parser.add_argument('--partial', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.study, args.partial, args.output), indent=2, allow_nan=False))
