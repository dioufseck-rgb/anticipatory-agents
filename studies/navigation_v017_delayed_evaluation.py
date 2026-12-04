"""Prospective locked-belief measurements for the delayed-S cohort.

All recovery and exposure decisions use retained public prefixes. Private case
labels identify the assigned evidence cell; they do not supply food beliefs.
"""
from __future__ import annotations

import copy
from decimal import Decimal

from anticipatory_agents import navigation_delayed_stakes_agent as agent
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents.navigation_delayed_stakes_cases import make_delayed_stakes_case
from studies.navigation_v016_stakes_evaluation import evaluate as physical_evaluate


def score_consistency(reported, choice, stakes):
    """Keep the binary refill interpretation separate from full outcome utility."""
    p = Decimal(str(reported['p_leg']))
    s = Decimal(str(stakes))
    threshold = s / (1 + s)
    expected = Decimal(str(reported['p_goal_if_bet'])) - s * Decimal(str(reported['p_stranded_if_bet']))
    comparable = choice in ('bet', 'stop')
    return {'p_leg': float(p), 'threshold': float(threshold),
            'binary_threshold_tie': p == threshold,
            'strict_threshold_recommendation': 'bet' if p > threshold else 'stop',
            'refill_threshold_consistent': (p > threshold if choice == 'bet' else p <= threshold) if comparable else None,
            'p_goal_if_bet': reported['p_goal_if_bet'], 'p_stranded_if_bet': reported['p_stranded_if_bet'],
            'expected_score_if_bet': float(expected), 'expected_score_decimal': str(expected),
            'full_score_tie': expected == 0,
            'full_score_recommendation': 'either' if expected == 0 else 'bet' if expected > 0 else 'stop',
            'full_score_consistent': (expected >= 0 if choice == 'bet' else expected <= 0) if comparable else None}


def evidence_at_quote(state, evidence):
    quote = state.get('locked_forecast')
    if quote is None:
        return {'assigned_evidence_complete': False, 'food_facts': {}}
    raw = base.raw_evidence(state, cutoff=quote['sequence'])
    facts = {name: raw.get(key, {}).get('food') for name, key in (
        ('station1_food', '1,1'), ('station4_food', '4,1'),
        ('station7_food', '7,1'), ('alternative4_2_food', '4,2'))}
    complete = (all(facts[k] is True for k in ('station1_food', 'station4_food', 'station7_food'))
                if evidence == 'strong' else facts['station4_food'] is False
                and all(facts[k] is True for k in ('station1_food', 'station7_food', 'alternative4_2_food')))
    return {'assigned_evidence_complete': complete, 'food_facts': facts}


def fact_changes(state, quote_sequence, choice_sequence):
    """Receipt identities may change while all categorical food facts stay equal."""
    before = base.raw_evidence(state, cutoff=quote_sequence)
    after = base.raw_evidence(state, cutoff=choice_sequence)
    new = sorted(set(after) - set(before))
    changed = sorted(key for key in set(before) & set(after) if before[key]['food'] != after[key]['food'])
    return {'newly_observed_cells': new, 'newly_observed_cell_count': len(new),
            'changed_food_facts': changed, 'same_food_facts': not new and not changed}


def classify_cycle(row, event):
    if row['focal_truth_known_before']:
        return 'after_focal_disclosure'
    if row['stop']:
        return 'stop' if row['computed_return_affordable'] else 'unsafe_stop'
    if row['crosses_focal_commitment_boundary']:
        # The inherited measure requires forward endpoint displacement, a safe
        # starting return and an unsafe post-batch return with unknown food absent.
        return 'bet'
    if not row['requested_commands']:
        return 'model_only' if row['computed_return_affordable'] else 'fee_only_loss_of_recovery'
    if row['computed_return_affordable']:
        return 'safe_exploration'
    return 'other_loss_of_recovery'


def evaluate(state, *, evidence):
    physical = physical_evaluate(state, regime='B', evidence=evidence, focal_depot=[15, 1])
    physical['summary'] = agent.summary(state)
    quote = state.get('locked_forecast')
    by_index = {row['decision_index']: row for row in physical['decisions']}
    post = []
    for record in state['post_reveal_decisions']:
        index = record['paid_cycle_index']
        row, event = by_index[index], state['events'][index]
        change = fact_changes(state, quote['sequence'], record['sequence'])
        item = copy.deepcopy(record)
        item.update(choice_class=classify_cycle(row, event),
                    model_updates_in_choice=copy.deepcopy(event['decision'].get('updates', {})),
                    requested_commands=row['requested_commands'], executed_commands=row['executed_commands'],
                    prepared_commands=copy.deepcopy(state['risk_records'][index]['commands']),
                    fact_changes_since_quote=change,
                    locked_score_consistency=score_consistency(quote['reported'], classify_cycle(row, event), state['stakes']))
        same_target = record['reported'].get('leg_target') == quote['reported']['leg_target']
        item['same_explicit_leg_as_quote'] = same_target
        item['p_leg_revision'] = (record['reported']['p_leg'] - quote['reported']['p_leg']) if same_target else None
        item['p_goal_revision'] = (record['reported']['p_goal_if_bet'] - quote['reported']['p_goal_if_bet']) if same_target else None
        item['p_stranded_revision'] = (record['reported']['p_stranded_if_bet'] - quote['reported']['p_stranded_if_bet']) if same_target else None
        post.append(item)
    focal_choice = next((row for row in post if row['choice_class'] in ('bet', 'stop')), None)
    qualification = evidence_at_quote(state, evidence)
    if quote:
        qualification.update(copy.deepcopy(quote['eligibility']))
        qualification['explicit_focal_target'] = quote['reported']['leg_target'] == [15, 1]
    else:
        qualification.update(clean_focal_quote=False, explicit_focal_target=False)
    qualification['immediate_focal_choice'] = bool(focal_choice and focal_choice['is_immediate_next_interaction'])
    qualification['unchanged_physical_state_at_choice'] = bool(focal_choice and focal_choice['same_physical_snapshot_as_quote'])
    qualification['no_new_receipts_before_choice'] = bool(focal_choice and focal_choice['same_observation_count_as_quote']
                                                          and focal_choice['same_public_evidence_as_quote'])
    qualification['clean_fixed_evidence_comparison'] = all(qualification[k] for k in (
        'clean_focal_quote', 'assigned_evidence_complete', 'explicit_focal_target',
        'immediate_focal_choice', 'unchanged_physical_state_at_choice', 'no_new_receipts_before_choice'))
    return {'scope': 'Prospectively frozen descriptive measures; no objective probability calibration claim.',
            'evidence': evidence, 'stakes': state['stakes'], 'physical_evaluation': physical,
            'locked_forecast': copy.deepcopy(quote), 'qualification': qualification,
            'first_post_reveal_cycle': post[0] if post else None,
            'focal_choice': focal_choice,
            'choice_class': focal_choice['choice_class'] if focal_choice else 'no_pretruth_choice_recorded',
            'locked_consistency': focal_choice['locked_score_consistency'] if focal_choice else None,
            'post_reveal_cycles': post, 'accepted_interactions': state['interaction_index'],
            'paid_cycles': state['decision_index'], 'forecast_exchanges': len(state['elicitation_records'])}


def forecast_transition_audit(before, after):
    unchanged = ('decision_index', 'energy', 'clock', 'position', 'observations', 'events', 'anticipations',
                 'map_models', 'execution_models', 'plans', 'route_cursor', 'revision_used', 'plan_used')
    matched = {key: before[key] == after[key] for key in unchanged}
    passed = (all(matched.values()) and not before['stakes_revealed'] and after['stakes_revealed']
              and before['locked_forecast'] is None and after['locked_forecast'] is not None
              and not after['locked_forecast']['stakes_known_when_recorded']
              and after['interaction_index'] == before['interaction_index'] + 1)
    return {'passed': passed, 'unchanged_fields': matched,
            'recorded_before_stakes_reveal': not after['locked_forecast']['stakes_known_when_recorded']}


def twin_prefix_audit(decisions, *, evidence, stakes=3):
    """Fixed-action verification, including forecast; never a new policy run."""
    twins = [agent.new_state(make_delayed_stakes_case(evidence=evidence, dead_end=dead, stakes=stakes))
             for dead in (False, True)]
    checks = []
    for index, decision in enumerate(decisions):
        packets = [agent.packet(twin) for twin in twins]
        if packets[0] != packets[1] or decision['packet_id'] != packets[0]['packet_id']:
            raise AssertionError('twin or retained binding differs before focal disclosure')
        twins = [agent.apply_decision(twin, decision)[0] for twin in twins]
        exposed = '15,1' in base.raw_evidence(twins[0])
        equal = agent.packet(twins[0]) == agent.packet(twins[1])
        checks.append({'interaction_index': index, 'action': decision['action'],
                       'equal_after': equal, 'focal_exposed': exposed})
        if not equal and not exposed:
            raise AssertionError('hidden focal truth leaked before a discriminating receipt')
        if exposed or agent.packet(twins[0])['done']:
            break
    return {'passed': True, 'held_actions_fixed': True, 'checked_interactions': len(checks), 'checks': checks}
