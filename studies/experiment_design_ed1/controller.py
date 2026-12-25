"""Bounded designer, common final selector and public prompt construction.

No oracle, optimizer, actual-world outcome stream or private evaluator is
imported. Designer text is never forwarded to the final selector.
"""
from copy import deepcopy
from dataclasses import dataclass
from math import isfinite

from .policy import legal_actions
from .provider import Call, EpisodeFailure, canonical
from .service import ExperimentService, SCHEMA, fixed_experiments

PROMPT_VERSION = 'ed1-controller-v2'
MODEL = 'gpt-5.4-2026-03-05'

WORLD = """Run a two-machine workshop with one shared technician. Minimize total
weighted tardiness: sum(weight * max(0, completion - due)). All times are minutes.
A job follows setup -> process -> await_inspection -> inspect. Setup and inspect
occupy the technician. Processing and rework do not. A machine stays occupied
until its job passes inspection. Nothing is preemptible. First inspections fail
independently with the stated probability. Failure immediately starts rework on
the same machine, then a separately requested second inspection always passes.
Jobs cannot start before release. Actions start one job, inspect one waiting job,
or wait until the next phase completion/job release. You will decide again after
events. An unreleased job's supplied release is known, but future inspection
outcomes are not observed. The simulated clock pauses during deliberation.

Model experiments follow fixed_rule_v1 after the chosen first action. This is a
supplied rule, not a learned or optimal future policy. It ranks available jobs
using priority = weight/(work + 16*wait) * exp(-max(0,due-work-now-wait)/(0.75*mean_work)),
where mean_work averages setup+process+inspect over jobs. Inspection work is
inspect + p_fail*(rework+inspect) unless a failure has already occurred. Starting
work is setup+process+inspect+p_fail*(rework+inspect), with priority multiplied
by 2. When a start is available, an unreleased job may justify waiting if its
corresponding priority is larger. Machine order then alphabetical job order
break ties. The rule observes inspection results only when they happen.

An experiment is hypothetical. Conditional costs are not unconditional costs;
condition probability is supplied separately. Reused replication IDs are shared
samples, not additional evidence. A truncated path's accrued cost omits its
unfinished jobs. Never treat that as a terminal total or treat missing paths as
zero. These simulations do not compute optimal-continuation action values.
"""

DESIGNER_SYSTEM = WORLD + """
You design model experiments for the next action. Return only a JSON object:
{"kind":"experiment","query": <request conforming to the supplied schema>}
or {"kind":"stop"}. Use the exact query_id, snapshot_id and model_version supplied
for this round. Choose the actions, conditions, horizon, replication count and
outputs useful to the current decision. Respect the remaining transition budget
and at most three design rounds. Stop when another experiment is not useful.
You are not the action selector: do not recommend an action or add commentary.
Past invalid requests consume a design round; feedback permits correction.
"""

SELECTOR_SYSTEM = WORLD + """
Choose exactly one currently legal action. Use the current public state,
observations, your factual worksheet and any normalized experimental evidence.
You may select a legal action that was not simulated. Return only JSON:
{"action":"<legal action ID>","worksheet":"<brief factual notes, at most 2000 characters>",
 "predictions":[{"job":"A","event":"completion","at":12.0}]}
Predictions are optional (an empty list is allowed), at most three, and must
refer to a future time. Allowed events: completion or ready_for_inspection.
Make only unconditional dated predictions; they expire at the next intervention
after this action. Do not include hidden reasoning or a step-by-step rationale.
The worksheet should preserve useful observations or commitments, not a private
reasoning transcript. Experiment-design commentary is not part of your input.
"""


@dataclass(frozen=True)
class ControllerConfig:
    model: str = MODEL
    reasoning: str = 'low'
    designer_tokens: int = 2048
    selector_tokens: int = 4096
    work_limit: int = 512
    max_design_rounds: int = 3


def public_evidence(ledger):
    """Only accepted specifications and normalized results; remove clock noise.

    Runtime metrics remain in the audit ledger. Omitting them from prompts also
    makes restart/replay input hashes stable. Rejected free-form input never
    reaches the selector.
    """
    evidence = []
    for entry in ledger:
        if entry['response']['status'] != 'ok':
            continue
        result = deepcopy(entry['response'])
        result.pop('wall_seconds', None)
        result.pop('cpu_seconds', None)
        for path in result['paths']:
            path['end_snapshot'].pop('jobs', None)  # already in current_state
        evidence.append({'request': deepcopy(entry['request']), 'result': result})
    return evidence


def public_context(service, worksheet, observations):
    return {'prompt_version': PROMPT_VERSION, 'response_format': 'JSON object', 'current_state': service.snapshot,
            'snapshot_id': service.snapshot_id, 'model_version': service.model_version,
            'failure_probability': service.failure_probability,
            'legal_actions': list(legal_actions(service.snapshot)),
            'worksheet': worksheet, 'recent_observations': deepcopy(observations[-8:])}


def validate_selection(value, state):
    if not isinstance(value, dict) or set(value) != {'action', 'worksheet', 'predictions'}:
        raise EpisodeFailure('invalid_selection_contract')
    if not isinstance(value['action'], str) or value['action'] not in legal_actions(state):
        raise EpisodeFailure('illegal_selected_action')
    if not isinstance(value['worksheet'], str) or len(value['worksheet']) > 2000:
        raise EpisodeFailure('invalid_worksheet')
    predictions = value['predictions']
    if not isinstance(predictions, list) or len(predictions) > 3:
        raise EpisodeFailure('invalid_predictions')
    for prediction in predictions:
        if not isinstance(prediction, dict) or set(prediction) != {'job', 'event', 'at'}:
            raise EpisodeFailure('invalid_prediction_contract')
        if not isinstance(prediction['job'], str) or prediction['job'] not in state['jobs']:
            raise EpisodeFailure('invalid_prediction_job')
        if prediction['event'] not in ('completion', 'ready_for_inspection'):
            raise EpisodeFailure('invalid_prediction_event')
        t = prediction['at']
        if type(t) not in (int, float) or not isfinite(t) or t <= state['now']:
            raise EpisodeFailure('invalid_prediction_time')
    return value


class Controller:
    def __init__(self, provider, arm, config=None, *, service_factory=ExperimentService):
        if arm not in ('D', 'F', 'A'):
            raise ValueError('unknown arm')
        self.provider, self.arm = provider, arm
        self.service_factory = service_factory
        self.config = config or ControllerConfig()
        if self.config.max_design_rounds != 3:
            raise ValueError('ED1 v1 freezes at most three design rounds')
        self.last_record = None

    def decide(self, state, *, decision_id, planning_seed, case_index, decision_index,
               worksheet='', observations=None, failure_probability=.3):
        config = self.config
        session = self.service_factory(state, planning_seed=planning_seed, failure_probability=failure_probability,
                                    work_limit=config.work_limit, max_rounds=config.max_design_rounds)
        context = public_context(session, worksheet, observations or [])
        design = []
        self.last_record = {'decision_id': decision_id, 'arm': self.arm, 'snapshot_id': session.snapshot_id,
                            'design_rounds': design, 'status': 'started'}
        try:
            if len(context['legal_actions']) < 2:
                raise ValueError('controller requires a nontrivial decision')
            if self.arm == 'F':
                fixed_experiments(session, case_index=case_index, decision_index=decision_index)
            if self.arm == 'A':
                for r in range(1, config.max_design_rounds + 1):
                    if session.budget.remaining == 0:
                        break
                    payload = {**context, 'query_schema': SCHEMA, 'next_query_id': f'q{r}',
                               'design_round': r, 'rounds_remaining_including_this': 4 - r,
                               'work_remaining': session.budget.remaining,
                               'experiments': public_evidence(session.ledger), 'validation_feedback': deepcopy(design)}
                    call = Call('designer', config.model, config.reasoning, config.designer_tokens,
                                DESIGNER_SYSTEM, payload)
                    try:
                        value = self.provider.complete(f'{decision_id}/design-{r}', call)
                    except EpisodeFailure as exc:
                        # Malformed completed JSON is an invalid design round;
                        # provider rejections/incomplete generations end the episode.
                        if str(exc) != 'invalid_json_output':
                            raise
                        value = None
                    if isinstance(value, dict) and value == {'kind': 'stop'}:
                        design.append({'round': r, 'status': 'stopped'})
                        break
                    valid_envelope = (isinstance(value, dict) and set(value) == {'kind', 'query'}
                                      and value['kind'] == 'experiment' and isinstance(value['query'], dict))
                    if not valid_envelope or value['query'].get('query_id') != f'q{r}':
                        # Count malformed envelopes as a service round, but do
                        # not echo free text or arbitrary query IDs to selector.
                        session.submit({})
                        design.append({'round': r, 'status': 'rejected', 'error': 'invalid_design_envelope_or_query_id'})
                        continue
                    result = session.submit(value['query'])
                    design.append({'round': r, 'status': result['status'],
                                   **({'error': result['error']} if result['status'] == 'rejected' else {})})
            payload = {**context, 'experiments': public_evidence(session.ledger)}
            selection = self.provider.complete(f'{decision_id}/select', Call(
                'selector', config.model, config.reasoning, config.selector_tokens, SELECTOR_SYSTEM, payload))
            selection = validate_selection(selection, state)
            self.last_record.update(status='selected', selection=deepcopy(selection))
            return selection
        except Exception as exc:
            self.last_record.update(status='failed', error_type=type(exc).__name__, error=str(exc))
            raise
        finally:
            session.invalidate()
            self.last_record.update(model_work=session.budget.used, native_simulator_calls=session.budget.simulator_calls,
                                    experiments=session.ledger)


class ScriptedBackend:
    """Offline plumbing fixture, explicitly NOT an LLM or research competitor.

    Requests a short unconditional comparison, then one conditional scenario,
    then stops. The selector always uses the supplied rule, ignoring forecasts.
    Therefore differences in its arm costs are bugs, not scientific findings.
    """
    name = 'scripted_fixture_v1'
    live = False

    def __init__(self):
        self.submissions = 0

    def submit(self, call):
        from .policy import fixed_rule
        from .provider import Reply
        self.submissions += 1
        p = call.payload
        if call.role == 'selector':
            value = {'action': fixed_rule(p['current_state'], p['failure_probability']),
                     'worksheet': 'Preserve active machine commitments; first-failure outcomes remain uncertain until observed.',
                     'predictions': []}
        elif p['design_round'] >= 3:
            value = {'kind': 'stop'}
        else:
            state = p['current_state']
            resolved = set(state['done']) | {m['job'] for m in state['machines'] if m['inspections']}
            jobs = sorted(set(state['jobs']) - resolved)
            conditions = [{'job': jobs[0], 'first_inspection': 'fail'}] if p['design_round'] == 2 and jobs else []
            roots = p['legal_actions']
            value = {'kind': 'experiment', 'query': {
                'query_id': p['next_query_id'], 'snapshot_id': p['snapshot_id'], 'model_version': p['model_version'],
                'query_type': 'compare_actions', 'root_actions': roots, 'conditions': conditions,
                'continuation_policy': 'fixed_rule_v1', 'horizon': {'kind': 'events', 'event_epochs': 4},
                'replications': 2, 'outputs': ['cost', 'remaining_commitments', 'readiness'],
            }}
        return Reply(f'resp_mock_{self.submissions}', 'completed', canonical(value))

    def retrieve(self, response_id):
        raise AssertionError('scripted responses complete synchronously')
