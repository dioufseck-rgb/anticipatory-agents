"""Prospective ablation measures, independent of eventual goal success."""
from __future__ import annotations

import copy
from anticipatory_agents import navigation_resource_agent as agent
from studies.navigation_v016_gap9_evaluation import route_approach


def decision_measure(before, after, decision):
    return route_approach(before, after, decision)


def evaluate(state, approaches):
    forecasts = state['forecasts']
    positive = [f for f in forecasts if f['food'] is True]
    first = min(forecasts, key=lambda f: f['sequence']) if forecasts else None
    first_positive = min(positive, key=lambda f: f['sequence']) if positive else None
    targets = [row for row in approaches if row['approach']]
    opportunities = [row for row in targets if row['first_sensor_entry_available_this_cycle']]
    aligned = [row for row in targets if row['actual_endpoint_is_first_sensor_entry']]
    short = [row for row in aligned if row['requested_short_batch']]
    metrics = agent.summary(state)
    projection_ids = sorted({f['projection_id'] for f in forecasts})
    positive_projection_ids = sorted({f['projection_id'] for f in positive})
    return {'any_food_projection': bool(projection_ids), 'any_positive_food_projection': bool(positive_projection_ids),
            'projection_ids': projection_ids, 'positive_projection_ids': positive_projection_ids,
            'captured_patterns': metrics['captured_patterns'], 'projected_instances': metrics['projected_instances'],
            'first_projection': copy.deepcopy(first), 'first_positive_projection': copy.deepcopy(first_positive),
            'any_short_predicted_look': bool(short), 'short_predicted_looks': len(short),
            'any_aligned_predicted_look': bool(aligned), 'aligned_predicted_looks': len(aligned),
            'full_four_aligned_looks': sum(not row['requested_short_batch'] for row in aligned),
            'predicted_depot_approaches': len(targets), 'sensor_entry_opportunities': len(opportunities),
            'passed_first_sensor_entry_batches': sum(row['passed_first_sensor_entry_in_prepared_batch'] for row in targets),
            'short_requests_all': sum(0 < row['requested_commands'] < state['batch_limit'] for row in approaches),
            'withdrawal_requests': sum(len(event['decision'].get('updates', {}).get('withdraw', [])) for event in state['events']),
            'projection_influenced_plans': metrics['projection_influenced_plans'],
            'rough_cost_adopted': 'rough' in agent.current_execution_model(state)['learned_terrains'],
            'outcome': metrics['outcome'], 'commands': metrics['elapsed_ticks'], 'paid_cycles': metrics['accepted_decisions'],
            'scope': 'Explicit model operations and predispatch predicted-route targets; informal forecasts require a separate descriptive reading.'}
