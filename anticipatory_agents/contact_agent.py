"""Owned terrain/body models, prospective contacts and persistent movement plans.

This is a deterministic synthetic coordination task, not a biomechanical model.
The numerical planner sees owned models only. Public observations are explicitly
allowlisted; a diagnostic is evidence, not an automatic model update.
"""
from __future__ import annotations

import copy

from . import kernel
from .kernel import canonical, digest
from .contact_cases import get_case, validate_case
from .contact_world import execute_step, scan_heights, proprioceptive_probe
from .contact_planner import plan_route


MODEL_SLOTS = {
    "environment": kernel.ModelSlot('terrain_models', 'active_terrain_id', None),
    "execution": kernel.ModelSlot('body_models', 'active_body_id', None),
}


DIAGNOSTIC_DURATION_MS = 250
IDLE_DURATION_MS = 250


def integer(value, name, low, high):
    return kernel.integer(value, name, low, high, interval_style=True)


def text(value, name):
    return kernel.nonempty_text(value, name)


def terrain_model(state):
    return kernel.current_model(state, MODEL_SLOTS["environment"])


def body_model(state):
    return kernel.current_model(state, MODEL_SLOTS["execution"])


def installed_plan(state):
    return kernel.current_record(state, "plans", "active_plan_id")


def done(state):
    return state['success'] or state['clock_ms'] >= state['horizon_ms']


def _memory(state, kind, **fields):
    kernel.append_memory(state, kind, clock_key='clock_ms', timestamp_key='at_ms', **fields)


def _install_plan(state, *, gait='fast', objective='duration', author='controller', reason='Replan from owned models.'):
    if done(state):
        raise ValueError('episode has ended')
    kernel.require_budget(state, "plan")
    terrain, body = terrain_model(state), body_model(state)
    plan = plan_route(state['grid'], terrain['heights_mm'], state['position'], state['goal'],
                      bias_mm=body['vertical_bias_mm'], gait=gait, objective=objective)
    plan.update({'id': f"plan-{len(state['plans']):03d}", 'created_at_ms': state['clock_ms'],
                 'author': author, 'reason': reason,
                 'dependencies': {'terrain_model_id': terrain['id'], 'body_model_id': body['id']},
                 'predicted_arrival_ms': None if plan['predicted_duration_ms'] is None else
                       state['clock_ms'] + plan['predicted_duration_ms']})
    plan['artifact_hash'] = digest(plan)
    kernel.install_plan_artifact(state, plan, reset_cursor=True)
    _memory(state, 'plan_installed', plan_id=plan['id'], dependencies=plan['dependencies'], gait=gait)
    return copy.deepcopy(plan)


def new_state(case=None, *, scenario='clean', agent_id='contact-agent',
              diagnostic_budget=4, plan_budget=6, revision_budget=8):
    case = validate_case(get_case(scenario) if case is None else case)
    text(agent_id, 'agent_id')
    integer(diagnostic_budget, 'diagnostic_budget', 0, 100)
    integer(plan_budget, 'plan_budget', 1, 100)
    integer(revision_budget, 'revision_budget', 0, 100)
    state = {'schema': 'contact-agent-v0.8', 'agent_id': agent_id, 'case': case,
             'clock_ms': 0, 'horizon_ms': case['horizon_ms'], 'attempted_moves': 0,
             'grid': copy.deepcopy(case['grid']), 'position': copy.deepcopy(case['start']),
             'start': copy.deepcopy(case['start']), 'goal': copy.deepcopy(case['goal']),
             'success': False, 'arrival_ms': None,
             'terrain_models': [{'id': 'terrain-000', 'heights_mm': copy.deepcopy(case['heights_mm']),
                                  'created_at_ms': 0, 'confidence': 'provisional',
                                  'evidence_ids': ['setup-000'], 'reason': 'Supplied initial height map.'}],
             'body_models': [{'id': 'body-000', 'vertical_bias_mm': 0, 'created_at_ms': 0,
                              'confidence': 'provisional', 'evidence_ids': ['setup-000'],
                              'reason': 'Supplied initial actuator calibration.'}],
             'active_terrain_id': 'terrain-000', 'active_body_id': 'body-000',
             'plans': [], 'active_plan_id': None, 'route_cursor': 0,
             'plan_budget': plan_budget, 'plan_used': 0, 'diagnostic_budget': diagnostic_budget,
             'diagnostic_used': 0, 'revision_budget': revision_budget, 'revision_used': 0,
             'observations': [], 'diagnostics': [], 'expectations': [], 'physical_history': [],
             'memory': [], 'events': [], 'invalid_decisions': [], 'decision_index': 0}
    _memory(state, 'setup', evidence_id='setup-000',
            reason='Height and actuator estimates are provisional; XY localization and occupancy are reliable.')
    _install_plan(state, author='supplied setup')
    if state['position'] == state['goal']:
        state['success'], state['arrival_ms'] = True, 0
    return state


def contract():
    return {
        'mission': 'Reach the goal within the public horizon_ms deadline. Success first, then smaller elapsed time, including diagnostics and contact recovery. Numerical model edits and plan installation have count costs but zero simulated time. LLM wall time is not simulated time.',
        'world': 'A synthetic height field on a cardinal XY grid. Occupancy and XY localization remain reliable. Initial heights and vertical actuator calibration may be inaccurate or become inaccurate. No disturbance type, magnitude or schedule is supplied. Horizontal spacing is 250 mm. This is not a human gait model.',
        'body': 'A landing command specifies relative vertical target u = believed next height minus believed current height minus believed vertical actuator bias. True vertical bias adds to u. The planned foot descends at 0.2 mm/ms near nominal contact at 300 ms.',
        'contact': 'Actual contact time = 300 + (u + true_bias - true_height_delta)/0.2 ms. Thus contact residual alone identifies a combination of terrain and execution errors. Positive residual is late contact; negative is early. Exact sensing is a simplifying assumption. Ordinary receipts do not expose true terrain delta or bias.',
        'gaits': 'fast: base 400 ms and contact support window +/-20 ms. cautious: base 700 ms and support window +/-120 ms. Both descend at 0.2 mm/ms. A stride is allocated base + round(0.5 * commanded_target_delta**2) ms. Thus identical physical commands have identical duration even if terrain and body estimates differ. Outside the support window, a fixed contact controller adds a 600 ms recoverable coordination pause. Changing gait widens a control margin; it does not change an estimated height.',
        'domain': 'Free-cell contacts inside the modeled stride finish at the target, including recovered contacts. A contact outside the modeled stroke is a stationary failed attempt with a 600 ms pause and no observed contact timestamp. Blocked targets remain stationary. There is no modeled fall, toe catch, momentum, uncertainty distribution or biological injury.',
        'persistence': 'The installed plan stores immutable commands and contact expectations. Model edits alone do not change these commands. Replan explicitly. Each attempted command consumes its route item, including a failed attempt. Diagnostics pause the route. An exhausted route, or a route whose next starting position differs from actual XY, idles in 250 ms increments until replanned.',
        'planning': 'A common Dijkstra solver uses ONLY owned height and body models, public grid, current XY and goal. The route minimizes commanded duration with slope-dependent cost. It does not read physical truth, observations or diagnostics. The controller chooses fast or cautious when replanning.',
        'diagnostics': 'scan_heights returns exact heights of the current and adjacent cells. probe_body returns current exact vertical actuator bias. Either costs 250 ms and one diagnostic. Neither changes models. The public motion equation permits joint inference from an ordinary receipt plus a suitable independent diagnostic; two diagnostics are not required. Pairing a later diagnostic with an earlier contact assumes the measured component stayed unchanged between them; current calibration is not automatically a measurement of past calibration.',
        'time': 'advance takes 1..4 route items. It stops at goal, a stationary outcome, or the deadline. A started stride is atomic: its full elapsed time is charged even if it crosses the deadline, and late goal arrival does not count as success. A recovery pause is handled by the fixed fast controller before the next LLM decision.',
        'actions': {'advance': {'steps': 'integer 1..4'}, 'scan_heights': {}, 'probe_body': {},
                    'revise_models': {'height_changes': 'optional nonempty unique {x,y,height_mm} list; integer heights [-500,500] at free cells',
                                      'vertical_bias_mm': 'optional integer [-40,40]; at least one model field',
                                      'confidence': 'provisional, supported or uncertain',
                                      'evidence_ids': 'nonempty unique list of existing setup, observation, diagnostic or plan IDs'},
                    'replan': {'gait': 'fast or cautious; optional, defaults to current plan gait'}},
        'decision_schema': 'Every action requires packet_id, action, rationale. Optional anticipation on advance: {next_contact_error_ms: number, reason: nonempty text}; it predicts the FIRST attempted route contact, before execution, and is scored separately from the installed model prediction. Reject unknown keys.',
        'self_representation': 'The controller, terrain model, body model, contact expectations, planner, installed route, fast feedback controller and memory are agent-owned components. The finite self reference names this same agent and its models. This is operational ownership, not a consciousness measure.'}


def evidence_ids(state):
    return sorted(kernel.evidence_ids(state, ('observations', 'diagnostics', 'plans')))


def packet(state):
    if done(state):
        return {'done': True, 'summary': summary(state)}
    plan = copy.deepcopy(installed_plan(state))
    plan['route_cursor'] = state['route_cursor']
    plan['remaining_commands'] = plan['commands'][state['route_cursor']:]
    self_id = f"{state['agent_id']}/self@{state['decision_index']}"
    result = {'done': False, 'agent_id': state['agent_id'], 'clock_ms': state['clock_ms'],
              'horizon_ms': state['horizon_ms'], 'attempted_moves': state['attempted_moves'],
              'decision_index': state['decision_index'], 'position': copy.deepcopy(state['position']),
              'goal': copy.deepcopy(state['goal']), 'grid': copy.deepcopy(state['grid']),
              'owned_terrain_model': copy.deepcopy(terrain_model(state)),
              'owned_body_model': copy.deepcopy(body_model(state)), 'installed_plan': plan,
              'recent_observations': copy.deepcopy(state['observations'][-8:]),
              'diagnostics': copy.deepcopy(state['diagnostics']), 'memory': copy.deepcopy(state['memory']),
              'available_evidence_ids': evidence_ids(state),
              'diagnostics_remaining': state['diagnostic_budget']-state['diagnostic_used'],
              'plan_installations_remaining': state['plan_budget']-state['plan_used'],
              'model_revisions_remaining': state['revision_budget']-state['revision_used'],
              'self_model': kernel.self_reference(state, {'self_model': self_id, 'environment_model': state['active_terrain_id'], 'body_model': state['active_body_id'], 'plan': state['active_plan_id'], 'contact_expectations': 'expectations', 'memory': 'memory', 'controller': 'external LLM', 'fast_feedback': 'bounded contact support controller'}, plan_dependencies=copy.deepcopy(installed_plan(state)['dependencies'])),
              'contract': contract()}
    result['packet_id'] = digest(result)
    return result


def _advance_one(state, anticipation=None):
    plan, cursor = installed_plan(state), state['route_cursor']
    command = copy.deepcopy(plan['commands'][cursor]) if cursor < len(plan['commands']) else None
    misaligned = command is not None and (command.get('predicted_from', state['position']) != state['position'] or
        abs(command['target'][0]-state['position'][0])+abs(command['target'][1]-state['position'][1]) != 1)
    if command is None or misaligned:
        state['clock_ms'] += IDLE_DURATION_MS
        observation = {'id': f"observation-{len(state['observations']):03d}",
                       'returned_at_ms': state['clock_ms'], 'outcome': 'route_misaligned' if misaligned else 'idle',
                       'from': copy.deepcopy(state['position']), 'to': copy.deepcopy(state['position']),
                       'elapsed_ms': IDLE_DURATION_MS, 'moved': False, 'recovery_required': False}
        state['observations'].append(observation)
        return copy.deepcopy(observation)
    expectation = {'id': f"expectation-{len(state['expectations']):03d}",
                   'committed_at_ms': state['clock_ms'], 'before_move_index': state['attempted_moves'],
                   'plan_id': plan['id'], 'route_index': cursor, 'dependencies': copy.deepcopy(plan['dependencies']),
                   'predicted_from': copy.deepcopy(command.get('predicted_from', state['position'])),
                   'predicted_contact_position': copy.deepcopy(command['target']),
                   'predicted_contact_ms': command['expected_contact_ms'],
                   'command_sha256': digest(command), 'controller_anticipation': copy.deepcopy(anticipation)}
    # Commit before calling physical dynamics. No post-contact backfill of predictions.
    expectation['commitment_sha256'] = digest(expectation)
    state['expectations'].append(copy.deepcopy(expectation))
    receipt = execute_step(state['case'], state['position'], command, state['attempted_moves'])
    state['physical_history'].append(copy.deepcopy(receipt))
    keys = ('from', 'to', 'target', 'moved', 'blocked', 'outcome', 'expected_contact_ms',
            'actual_contact_ms', 'contact_error_ms', 'contact_direction', 'recovery_required',
            'recovery_delay_ms', 'elapsed_ms')
    observation = {k: copy.deepcopy(receipt[k]) for k in keys if k in receipt}
    state['clock_ms'] += receipt['elapsed_ms']
    state['position'] = copy.deepcopy(receipt['to'])
    state['attempted_moves'] += 1
    state['route_cursor'] += 1
    observation.update({'id': f"observation-{len(state['observations']):03d}",
                        'returned_at_ms': state['clock_ms'], 'move_index': state['attempted_moves']-1,
                        'plan_id': plan['id'], 'route_index': cursor, 'expectation_id': expectation['id'],
                        'issued_command': command,
                        'prediction_error_ms': receipt.get('contact_error_ms')})
    if anticipation is not None:
        actual = receipt.get('contact_error_ms')
        observation['controller_anticipation_check'] = {'predicted_error_ms': anticipation['next_contact_error_ms'],
            'actual_error_ms': actual, 'absolute_error_ms': None if actual is None else
                abs(actual-anticipation['next_contact_error_ms'])}
    state['observations'].append(observation)
    if state['position'] == state['goal'] and state['clock_ms'] <= state['horizon_ms']:
        state['success'], state['arrival_ms'] = True, state['clock_ms']
    _memory(state, 'contact_observed', observation_id=observation['id'],
            error_ms=observation.get('contact_error_ms'), outcome=observation['outcome'])
    return copy.deepcopy(observation)


def _revise(state, decision):
    kernel.require_budget(state, "revision")
    changes, bias = decision.get('height_changes'), decision.get('vertical_bias_mm')
    if changes is None and bias is None:
        raise ValueError('at least one model field is required')
    confidence = kernel.validate_confidence(decision.get("confidence"), error='invalid confidence')
    ids = kernel.validate_evidence(decision.get("evidence_ids"), evidence_ids(state),
        require_nonempty=True, error='evidence_ids must uniquely reference existing evidence')
    shared = {'created_at_ms': state['clock_ms'], 'confidence': confidence,
              'evidence_ids': list(ids), 'reason': decision['rationale']}
    if changes is not None:
        if not isinstance(changes, list) or not changes:
            raise ValueError('height_changes must be a nonempty list')
        heights, seen = copy.deepcopy(terrain_model(state)['heights_mm']), set()
        for change in changes:
            if not isinstance(change, dict) or set(change) != {'x', 'y', 'height_mm'}:
                raise ValueError('height change must have exactly x, y, height_mm')
            y = integer(change['y'], 'y', 0, len(state['grid'])-1)
            x = integer(change['x'], 'x', 0, len(state['grid'][0])-1)
            height = integer(change['height_mm'], 'height_mm', -500, 500)
            if state['grid'][y][x] != '.' or (x, y) in seen:
                raise ValueError('height changes require unique free cells')
            seen.add((x, y))
            heights[y][x] = height
        model = {'id': f"terrain-{len(state['terrain_models']):03d}", 'heights_mm': heights, **shared}
        model = kernel.register_model(state, MODEL_SLOTS["environment"], model)
        kernel.adopt_model(state, MODEL_SLOTS["environment"], model)
    if bias is not None:
        integer(bias, 'vertical_bias_mm', -40, 40)
        model = {'id': f"body-{len(state['body_models']):03d}", 'vertical_bias_mm': bias, **shared}
        model = kernel.register_model(state, MODEL_SLOTS["execution"], model)
        kernel.adopt_model(state, MODEL_SLOTS["execution"], model)
    kernel.spend_budget(state, "revision")
    _memory(state, 'models_revised', terrain_model_id=state['active_terrain_id'], body_model_id=state['active_body_id'],
            installed_plan_unchanged=state['active_plan_id'], evidence_ids=ids)
    return {'terrain_model_id': state['active_terrain_id'], 'body_model_id': state['active_body_id'],
            'installed_plan_unchanged': state['active_plan_id']}


ACTION_FIELDS = {'advance': {'steps', 'anticipation'}, 'scan_heights': set(), 'probe_body': set(), 'revise_models': {'height_changes', 'vertical_bias_mm', 'confidence', 'evidence_ids'}, 'replan': {'gait'}}

DECISION_SCHEMA = kernel.DecisionSchema(
    ACTION_FIELDS, common_fields=frozenset({"packet_id", "action", "rationale"}),
    object_error="decision must be an object", binding_error="packet_id is missing or stale",
    action_error="unknown action or decision keys", fields_error="unknown action or decision keys",
    reason_first=True)


def _action_advance(state, decision):
    action = decision["action"]
    reason = decision["rationale"]
    steps = integer(decision.get('steps'), 'steps', 1, 4)
    anticipation = decision.get('anticipation')
    if anticipation is not None:
        import math
        if not isinstance(anticipation, dict) or set(anticipation) != {'next_contact_error_ms', 'reason'}:
            raise ValueError('anticipation requires next_contact_error_ms and reason')
        value = anticipation['next_contact_error_ms']
        if isinstance(value, bool) or not isinstance(value, (int, float)) or abs(value) > 10000 or (not math.isfinite(value)):
            raise ValueError('invalid anticipated error')
        text(anticipation['reason'], 'anticipation reason')
        if state['route_cursor'] >= len(installed_plan(state)['commands']):
            raise ValueError('contact anticipation requires a remaining route command')
    result = []
    for index in range(steps):
        result.append(_advance_one(state, anticipation if index == 0 else None))
        if done(state) or not result[-1]['moved']:
            break
    return result


def _action_diagnostic(state, decision):
    action = decision["action"]
    reason = decision["rationale"]
    kernel.require_budget(state, "diagnostic")
    state['clock_ms'] += DIAGNOSTIC_DURATION_MS
    evidence = scan_heights(state['case'], state['position']) if action == 'scan_heights' else proprioceptive_probe(state['case'], state['attempted_moves'])
    result = {'id': f"diagnostic-{len(state['diagnostics']):03d}", 'kind': action, 'sampled_at_ms': state['clock_ms'], 'attempted_moves': state['attempted_moves'], 'position': copy.deepcopy(state['position']), 'evidence': evidence, 'duration_ms': DIAGNOSTIC_DURATION_MS}
    state['diagnostics'].append(result)
    kernel.spend_budget(state, "diagnostic")
    _memory(state, 'diagnostic_observed', diagnostic_id=result['id'], kind_name=action)
    return result


def _action_revise_models(state, decision):
    action = decision["action"]
    reason = decision["rationale"]
    result = _revise(state, decision)
    return result


def _action_replan(state, decision):
    action = decision["action"]
    reason = decision["rationale"]
    result = _install_plan(state, gait=decision.get('gait', installed_plan(state)['gait']), reason=decision['rationale'])
    return result


def _finalize_decision(state, original, decision, result, request):
    state['events'].append({'decision_index': state['decision_index'], 'at_ms': original['clock_ms'], 'decision': copy.deepcopy(decision), 'result': copy.deepcopy(result)})


def apply_decision(state, decision):
    """Apply the common atomic lifecycle to this domain's registered actions."""
    return kernel.run_decision(state, decision, packet_fn=packet,
        schema=DECISION_SCHEMA, handlers={
            'advance': _action_advance,
            'scan_heights': _action_diagnostic,
            'probe_body': _action_diagnostic,
            'revise_models': _action_revise_models,
            'replan': _action_replan},
        finalize=_finalize_decision)


def summary(state, evaluator=False):
    contacts = [o for o in state['observations'] if o.get('actual_contact_ms') is not None]
    errors = [abs(o['contact_error_ms']) for o in contacts]
    result = {'success': state['success'], 'arrival_ms': state['arrival_ms'], 'elapsed_ms': state['clock_ms'],
              'final_position': copy.deepcopy(state['position']), 'goal': copy.deepcopy(state['goal']),
              'attempted_moves': state['attempted_moves'], 'contact_count': len(contacts),
              'recovery_events': sum(bool(o.get('recovery_required')) for o in state['observations']),
              'early_contacts': sum(o['contact_error_ms'] < 0 for o in contacts),
              'late_contacts': sum(o['contact_error_ms'] > 0 for o in contacts),
              'exact_contact_predictions': errors.count(0), 'mean_absolute_contact_error_ms': sum(errors)/len(errors) if errors else None,
              'max_absolute_contact_error_ms': max(errors) if errors else None,
              'diagnostics_used': state['diagnostic_used'], 'plan_installations': state['plan_used'],
              'model_revisions': state['revision_used'], 'accepted_decisions': state['decision_index'],
              'rejected_decisions': len(state['invalid_decisions']),
              'final_terrain_model_id': state['active_terrain_id'], 'final_body_model_id': state['active_body_id']}
    if evaluator:
        result['case_id'] = state['case']['id']
        result['scenario'] = state['case']['scenario']
    return result


def public_episode(state):
    keys = ('schema', 'agent_id', 'grid', 'start', 'goal', 'terrain_models', 'body_models', 'plans',
            'observations', 'diagnostics', 'expectations', 'memory', 'events', 'invalid_decisions')
    return {**{k: copy.deepcopy(state[k]) for k in keys}, 'summary': summary(state)}
