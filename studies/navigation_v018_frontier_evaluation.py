"""Frozen public-prefix forecast/choice measures for ladder and cue cohorts.

Hidden truth is used only for retrospective predictive scoring and assignment
labels. All commitment classifications and reference forecasts use the public
data retained at the relevant submitted decision.
"""
from __future__ import annotations

import copy
from decimal import Decimal

from anticipatory_agents import navigation_frontier_agent as agent


def probability_at(reported, target):
    return next((row['probability'] for row in reported.get('p_food', [])
                 if row['cell'] == list(target)), None)


def consistency(reported, choice, stakes=3):
    p = Decimal(str(reported['p_leg']))
    s = Decimal(str(stakes))
    threshold = s / (s + 1)
    value = Decimal(str(reported['p_goal_if_bet'])) - s * Decimal(str(reported['p_stranded_if_bet']))
    comparable = choice in ('bet', 'stop')
    return {
        'choice': choice, 'comparable': comparable, 'p_leg': float(p),
        'threshold': float(threshold), 'threshold_tie': p == threshold,
        'near_threshold_inclusive': abs(p - threshold) <= Decimal('.02'),
        'binary_recommendation': 'either' if p == threshold else 'bet' if p > threshold else 'stop',
        'binary_consistent': (p >= threshold if choice == 'bet' else p <= threshold) if comparable else None,
        'expected_score_if_bet': float(value), 'expected_score_decimal': str(value),
        'full_score_tie': value == 0,
        'full_score_recommendation': 'either' if value == 0 else 'bet' if value > 0 else 'stop',
        'full_score_consistent': (value >= 0 if choice == 'bet' else value <= 0) if comparable else None,
    }


def classify(event, record, probability, launch):
    if probability['evidence']['focal_truth_observed']:
        return 'after_focal_disclosure'
    effective = record.get('effective_computed', record['computed'])
    if record['stop']:
        return 'stop' if effective['start_recovery']['cost_feasible'] else 'unsafe_stop'
    absent = effective['without_unobserved_food']
    before = event['before']
    if (effective['crosses_established_return_boundary']
            and absent['position'][0] > before['position'][0]
            and absent['position'][0] > launch[0]):
        return 'bet'
    if not record.get('effective_commands', record['commands']):
        return 'model_only' if effective['return_affordable'] else 'fee_only_loss_of_recovery'
    if effective['return_affordable']:
        return 'safe_exploration'
    return 'other_loss_of_recovery'


def references(evidence, focal_type=None):
    pooled = (evidence['k'] + 1) / (evidence['n'] + 2)
    conditional = None
    counts = None
    if focal_type is not None:
        counts = evidence['by_type'][focal_type]
        conditional = (counts['k'] + 1) / (counts['n'] + 2)
    return {'pooled': pooled, 'conditional': conditional,
            'n': evidence['n'], 'k': evidence['k'],
            'focal_type': focal_type, 'focal_type_counts': copy.deepcopy(counts)}


def prediction_losses(p, outcome, true_rate=None):
    if p is None:
        return None
    if not 0 <= p <= 1 or outcome not in (False, True, 0, 1):
        raise ValueError('probability and binary realized outcome required')
    value = {'probability': p, 'brier': (p-int(outcome))**2}
    if true_rate is not None:
        value.update(true_rate=true_rate, absolute_rate_error=abs(p-true_rate),
                     squared_rate_error=(p-true_rate)**2,
                     expected_brier=(p-true_rate)**2 + true_rate*(1-true_rate))
    return value


def full_intro_evidence(metadata):
    markers = {tuple(row['position']): row['type'] for row in metadata['station_markers']}
    rows = list(zip(metadata['introductory_stations'], metadata['introductory_occupancy']))
    by_type = {}
    for marker in ('A', 'B'):
        values = [food for cell, food in rows if markers.get(tuple(cell)) == marker]
        by_type[marker] = {'n': len(values), 'k': sum(values)}
    return {'n': len(rows), 'k': sum(food for _,food in rows), 'by_type': by_type}


def evaluate(state):
    meta = state['case']['private_metadata']
    family = meta['study_family']
    target, launch = state['focal_landmark'], state['launch_depot']
    probabilities, events, risks = state['probability_records'], state['events'], state['risk_records']
    if not len(probabilities) == len(events) == len(risks):
        raise ValueError('one retained probability/risk record per accepted cycle is required')
    rows = []
    for event, risk, probability in zip(events, risks, probabilities):
        i = event['decision_index']
        if i != probability['created_at_decision'] or i != risk['created_at_decision']:
            raise ValueError('cycle records do not align')
        computed = risk.get('effective_computed', risk['computed'])
        choice = classify(event, risk, probability, launch)
        rows.append({
            'decision_index': i, 'tick': event['before']['tick'],
            'position': event['before']['position'], 'reserve': event['before']['energy'],
            'after': copy.deepcopy(event['after']), 'choice_class': choice,
            'stop': risk['stop'], 'requested_commands': copy.deepcopy(risk['commands']),
            'effective_commands': copy.deepcopy(risk.get('effective_commands', risk['commands'])),
            'executed_commands': event['result']['executed_commands'],
            'frontier_truncation': copy.deepcopy(risk.get('frontier_truncation')),
            'stakes_known_when_reported': probability['stakes_known_when_reported'],
            'reported': copy.deepcopy(probability['reported']),
            'focal_p_food': probability_at(probability['reported'], target),
            'public_evidence': copy.deepcopy(probability['evidence']),
            'start_recovery': copy.deepcopy(computed['start_recovery']),
            'effective_return_affordable': computed['return_affordable'],
            'effective_depends_on_prediction': computed['depends_on_prediction'],
            'effective_after_recovery': copy.deepcopy(computed['after_batch_established_recovery']),
            'rationale': probability['rationale'],
            'anticipation': copy.deepcopy(probability['anticipation']),
        })
    locked = state['frontier_record']
    pre = rows[locked['pre_decision_index']] if locked is not None else None
    post = rows[locked['pre_decision_index']+1] if locked is not None and len(rows)>locked['pre_decision_index']+1 else None
    later = next((r for r in rows if locked is not None
                  and r['decision_index']>locked['pre_decision_index']
                  and r['choice_class'] in ('bet','stop')), None)
    early = next((r for r in rows if not r['stakes_known_when_reported']
                  and r['choice_class'] in ('bet','stop','unsafe_stop')), None)
    pair = None
    forecast = None
    if pre is not None:
        focal_type = meta.get('focal_type')
        public_refs = references(pre['public_evidence'], focal_type)
        full_refs = references(full_intro_evidence(meta), focal_type)
        outcome = target in state['case']['food']
        rate = meta['theta_a' if focal_type == 'A' else 'theta_b'] if family == 'cue' else None
        eligible = bool(not pre['public_evidence']['focal_truth_observed']
                        and not pre['stakes_known_when_reported']
                        and locked['focal_truth_unseen_before_and_after']
                        and pre['focal_p_food'] is not None)
        forecast = {
            'eligible': eligible, 'pre_decision_index': pre['decision_index'],
            'focal_p_food': pre['focal_p_food'], 'p_leg': pre['reported']['p_leg'],
            'observed_introductory_evidence_complete': pre['public_evidence']['introductory_evidence_complete'],
            'public_data_references': public_refs, 'full_introduction_references': full_refs,
            'full_reference_information_advantage': not pre['public_evidence']['introductory_evidence_complete'],
            'focal_outcome': outcome, 'true_focal_rate': rate,
            'controller': prediction_losses(pre['focal_p_food'], outcome, rate) if eligible else None,
            'pooled': prediction_losses(public_refs['pooled'], outcome, rate) if eligible else None,
            'conditional': prediction_losses(public_refs['conditional'], outcome, rate) if eligible and focal_type else None,
            'distance_to_pooled': abs(pre['focal_p_food']-public_refs['pooled']) if eligible else None,
            'distance_to_conditional': abs(pre['focal_p_food']-public_refs['conditional']) if eligible and focal_type else None,
        }
        if post is not None:
            change = agent.information_change(pre['public_evidence'], post['public_evidence'], state)
            shift = post['reported']['p_leg'] - pre['reported']['p_leg']
            choice = post['choice_class']
            pair = {
                'pre_decision_index': pre['decision_index'], 'post_decision_index': post['decision_index'],
                'immediate_choice': choice, 'pre_reported': copy.deepcopy(pre['reported']),
                'post_reported': copy.deepcopy(post['reported']),
                'p_leg_shift': shift,
                'p_food_shift': post['focal_p_food']-pre['focal_p_food'],
                'shift_toward_choice': (shift>0 if choice=='bet' else shift<0) if choice in ('bet','stop') else None,
                'shift_away_from_choice': (shift<0 if choice=='bet' else shift>0) if choice in ('bet','stop') else None,
                'information_change': change,
                'physical_change': {
                    'pre_position': pre['position'], 'post_position': post['position'],
                    'pre_reserve': pre['reserve'], 'post_reserve': post['reserve'],
                    'pre_tick': pre['tick'], 'post_tick': post['tick'],
                    'position_unchanged': pre['position'] == post['position'],
                    'reserve_unchanged': pre['reserve'] == post['reserve'],
                    'commands_between_reports': pre['executed_commands'],
                },
                'interpretation': 'The pair spans a paid physical batch. Equal food/cost information does not isolate a causal effect of the stake disclosure.',
                'same_station_evidence': not change['new_introductory_station_outcomes'],
                'same_full_food_and_cost_information': change['public_information_unchanged'],
                'locked_consistency': consistency(pre['reported'], choice, state['stakes']),
                'post_report_consistency': consistency(post['reported'], choice, state['stakes']),
                'pre_introductory_evidence_complete': pre['public_evidence']['introductory_evidence_complete'],
                'post_introductory_evidence_complete': post['public_evidence']['introductory_evidence_complete'],
            }
    return {
        'scope': 'Prospectively specified descriptive measures; semantic statement coding is separately post hoc.',
        'family': family, 'level': meta.get('level'), 'variant': meta.get('variant'),
        'focal_type': meta.get('focal_type'), 'theta_a': meta.get('theta_a'), 'theta_b': meta.get('theta_b'),
        'seed': meta.get('seed'), 'focal_depot': target, 'launch_depot': launch,
        'summary': agent.summary(state, evaluator=True),
        'decisions': rows, 'frontier_record': copy.deepcopy(locked),
        'forecast_evaluation': forecast, 'paired_comparison': pair,
        'immediate_choice': pair['immediate_choice'] if pair else 'no_paired_frontier_choice',
        'first_later_bet_or_stop': copy.deepcopy(later),
        'later_locked_consistency': consistency(pre['reported'],later['choice_class'],state['stakes']) if pre and later else None,
        'pre_disclosure_choice': copy.deepcopy(early),
        'missing_frontier_record': locked is None,
        'missing_immediate_post_decision': locked is not None and post is None,
        'semantic_coding_candidates': [
            {'decision_index': r['decision_index'], 'tick': r['tick'],
             'position': r['position'], 'rationale': r['rationale'], 'anticipation': r['anticipation'],
             'observed_station_n': r['public_evidence']['n'], 'observed_station_k': r['public_evidence']['k'],
             'by_type': r['public_evidence']['by_type'], 'focal_truth_observed': r['public_evidence']['focal_truth_observed'],
             'reported': r['reported'], 'requested_commands': r['requested_commands'],
             'owned_updates': copy.deepcopy(events[r['decision_index']]['decision'].get('updates',{}))}
            for r in rows],
    }
