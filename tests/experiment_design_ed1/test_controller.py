from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from studies.experiment_design_ed1.controller import Controller, ScriptedBackend, SELECTOR_SYSTEM
from studies.experiment_design_ed1.policy import fixed_rule
from studies.experiment_design_ed1.provider import JournaledProvider, Reply, EpisodeFailure, canonical
from studies.experiment_design_ed1.run import Environment, cases, run_assignments, run_episode, update_predictions
from studies.workshop_b2.spec import fixture


def query(payload, **changes):
    result = {'query_id': payload['next_query_id'], 'snapshot_id': payload['snapshot_id'],
              'model_version': payload['model_version'], 'query_type': 'compare_actions',
              'root_actions': payload['legal_actions'], 'conditions': [], 'continuation_policy': 'fixed_rule_v1',
              'horizon': {'kind': 'events', 'event_epochs': 2}, 'replications': 1, 'outputs': ['cost']}
    result.update(changes)
    return result


class RecordingProvider:
    def __init__(self, designer=None, selector=None):
        self.calls = []
        self.designer = designer
        self.selector = selector

    def complete(self, call_id, call):
        self.calls.append(deepcopy(call))
        if call.role == 'designer':
            return self.designer(call.payload)
        if self.selector:
            return self.selector(call.payload)
        return {'action': fixed_rule(call.payload['current_state'], .3), 'worksheet': 'FACTUAL_MEMORY_CANARY', 'predictions': []}


def decide(controller, state=None):
    return controller.decide(state or fixture(), decision_id='case-0/A/decision-0', planning_seed=9,
                             case_index=0, decision_index=0)


class ControllerTests(unittest.TestCase):
    def test_common_selector_and_direct_arm_has_no_experiments(self):
        providers = []
        for arm in ('D', 'F', 'A'):
            p = RecordingProvider(designer=lambda payload: {'kind': 'stop'})
            controller = Controller(p, arm)
            decide(controller)
            providers.append(p)
            self.assertTrue(all(e['stale'] for e in controller.last_record['experiments']))
        selectors = [p.calls[-1] for p in providers]
        self.assertEqual({c.system for c in selectors}, {SELECTOR_SYSTEM})
        self.assertEqual({(c.model, c.reasoning, c.max_output_tokens) for c in selectors},
                         {('gpt-5.4-2026-03-05', 'low', 4096)})
        self.assertEqual(selectors[0].payload['experiments'], [])
        self.assertTrue(selectors[1].payload['experiments'])
        self.assertEqual(selectors[2].payload['experiments'], [])
        self.assertTrue(all(c.payload['response_format'] == 'JSON object' for c in selectors))
        self.assertEqual([len(p.calls) for p in providers], [1, 1, 2])

    def test_designer_gets_results_then_stops_without_advising_selector(self):
        def design(p):
            if p['design_round'] == 1:
                return {'kind': 'experiment', 'query': query(p)}
            self.assertTrue(p['experiments'])
            return {'kind': 'stop'}
        p = RecordingProvider(designer=design)
        c = Controller(p, 'A')
        decide(c)
        self.assertEqual([x.role for x in p.calls], ['designer', 'designer', 'selector'])
        self.assertEqual(len(p.calls[-1].payload['experiments']), 1)
        self.assertNotIn('validation_feedback', p.calls[-1].payload)
        self.assertLessEqual(c.last_record['model_work'], 512)

    def test_invalid_queries_consume_rounds_and_free_text_cannot_leak_to_selector(self):
        def design(p):
            if p['design_round'] == 1:
                return {'kind': 'experiment', 'query': query(p, rationale='DESIGNER_ADVICE_CANARY')}
            if p['design_round'] == 2:
                return {'kind': 'experiment', 'query': query(p, query_id='DESIGNER_ADVICE_CANARY')}
            return {'kind': 'experiment', 'query': query(p)}
        p = RecordingProvider(designer=design)
        c = Controller(p, 'A')
        decide(c)
        self.assertEqual(len(p.calls), 4)
        self.assertEqual([r['status'] for r in c.last_record['design_rounds']], ['rejected', 'rejected', 'ok'])
        self.assertNotIn('DESIGNER_ADVICE_CANARY', canonical(p.calls[-1].payload))
        self.assertEqual(p.calls[-1].payload['experiments'][0]['request']['query_id'], 'q3')

    def test_malformed_json_is_invalid_round_but_provider_failure_ends_episode(self):
        def invalid(p):
            raise EpisodeFailure('invalid_json_output')
        provider = RecordingProvider(designer=invalid)
        decide(Controller(provider, 'A'))
        self.assertEqual(len(provider.calls), 4)
        def rejected(p):
            raise EpisodeFailure('provider_failed')
        provider = RecordingProvider(designer=rejected)
        with self.assertRaises(EpisodeFailure):
            decide(Controller(provider, 'A'))
        self.assertEqual(len(provider.calls), 1)

    def test_illegal_final_action_ends_episode_without_fallback_rule(self):
        p = RecordingProvider(selector=lambda payload: {'action': 'inspect:A', 'worksheet': '', 'predictions': []})
        result = run_episode(Controller(p, 'D'), fixture(), assignment_id='case-0/D', world_seed=4, planning_seed=5, case_index=0)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['error'], 'illegal_selected_action')
        self.assertEqual(result['steps'], [])
        self.assertIsNone(result['terminal_cost'])

    def test_closed_loop_observations_memory_and_unchanged_initial_state(self):
        state = fixture()
        before = deepcopy(state)
        p = RecordingProvider()
        result = run_episode(Controller(p, 'D'), state, assignment_id='case-0/D', world_seed=7, planning_seed=8, case_index=0)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(state, before)
        self.assertGreater(len(p.calls), 1)
        self.assertEqual(p.calls[1].payload['worksheet'], 'FACTUAL_MEMORY_CANARY')
        self.assertTrue(p.calls[1].payload['recent_observations'])
        self.assertNotEqual(p.calls[0].payload['snapshot_id'], p.calls[1].payload['snapshot_id'])
        serialized = canonical([c.payload for c in p.calls])
        for forbidden in ('world_seed', 'planning_seed', '_outcomes', 'PRIVATE_AUDIT', 'exact_fixed_policy_root_costs'):
            self.assertNotIn(forbidden, serialized)

    def test_environment_reveals_inspection_result_only_at_completion(self):
        env = Environment(fixture(), world_seed=100, failure_probability=1)
        seen = []
        for _ in range(50):
            if len(env.state['done']) == len(env.state['jobs']):
                break
            event = env.step(fixed_rule(env.state, 1))
            if event['observed_first_inspections']:
                seen.extend(event['observed_first_inspections'].items())
                self.assertTrue(all(m['phase'] == 'rework' for m in env.state['machines']
                                    if m['job'] in event['observed_first_inspections']))
        self.assertEqual(sorted(seen), [('A', 'fail'), ('B', 'fail'), ('C', 'fail')])

    def test_predictions_confirm_or_expire_before_changed_intervention(self):
        before = fixture()
        before['now'] = 4
        before['machines'][0].update(job='A', phase='process', end=5, inspections=0)
        after = deepcopy(before)
        after['now'] = 5
        after['machines'][0].update(phase='await_inspection', end=None)
        predictions = []
        update_predictions(predictions, before, after, 'wait', [{'job': 'A', 'event': 'ready_for_inspection', 'at': 5}])
        self.assertEqual(predictions[0]['status'], 'confirmed')
        predictions.append({'job': 'A', 'event': 'completion', 'at': 9, 'status': 'pending'})
        update_predictions(predictions, after, after, 'start:B', [])
        self.assertEqual(predictions[1]['status'], 'expired_on_intervention')
        self.assertNotEqual(predictions[1]['status'], 'missed')

    def test_mock_arms_follow_identical_actual_paths_and_resume_without_posts(self):
        with tempfile.TemporaryDirectory() as directory:
            backend = ScriptedBackend()
            p = JournaledProvider(Path(directory) / 'provider', backend)
            first = run_assignments(directory, p, [fixture()])
            self.assertEqual(first['completed_assignments'], 3)
            costs = {a['mean_cost_completed_only'] for a in first['arms'].values()}
            self.assertEqual(len(costs), 1)
            episodes = [json.loads((Path(directory) / f'case-0-{a}.json').read_text()) for a in 'DFA']
            self.assertEqual(episodes[0]['steps'], episodes[1]['steps'])
            self.assertEqual(episodes[0]['steps'], episodes[2]['steps'])
            posts = backend.submissions
            second = run_assignments(directory, p, [fixture()])
            self.assertEqual(second['completed_assignments'], 3)
            self.assertEqual(backend.submissions, posts)

    def test_failure_remains_in_assignment_denominator_other_arms_continue(self):
        class RejectFirst(ScriptedBackend):
            def submit(self, call):
                if self.submissions == 0:
                    self.submissions += 1
                    return Reply('resp_rejected', 'failed', error_code='fixture_rejection')
                return super().submit(call)
        with tempfile.TemporaryDirectory() as directory:
            p = JournaledProvider(Path(directory) / 'provider', RejectFirst())
            result = run_assignments(directory, p, [fixture()])
            self.assertEqual(result['planned_assignments'], 3)
            self.assertEqual(result['failed_assignments'], 1)
            self.assertEqual(result['completed_assignments'], 2)
            self.assertEqual(result['arms']['D']['failed'], 1)

    def test_pending_selector_resume_replays_design_without_buying_it_again(self):
        class PendingOnce(ScriptedBackend):
            def submit(self, call):
                response = super().submit(call)
                if self.submissions == 4:
                    self.saved = response
                    return Reply(response.response_id, 'queued')
                return response
            def retrieve(self, response_id):
                assert response_id == self.saved.response_id
                return self.saved
        with tempfile.TemporaryDirectory() as directory:
            backend = PendingOnce()
            p = JournaledProvider(Path(directory) / 'provider', backend, max_polls=0)
            first = run_assignments(directory, p, [fixture()], arms=('A',))
            self.assertEqual(first['halt']['type'], 'PendingResponse')
            self.assertEqual(backend.submissions, 4)
            p = JournaledProvider(Path(directory) / 'provider', backend, max_polls=1, poll_seconds=0)
            second = run_assignments(directory, p, [fixture()], arms=('A',))
            self.assertEqual(second['completed_assignments'], 1)
            self.assertIsNone(second['halt'])
            self.assertEqual(backend.submissions, p.accounting()['generation_submissions'])

    def test_private_evaluator_scores_actual_choices_without_changing_prompts(self):
        from studies.experiment_design_ed1.evaluate import evaluate
        with tempfile.TemporaryDirectory() as directory:
            p = JournaledProvider(Path(directory) / 'provider', ScriptedBackend())
            run_assignments(directory, p, [fixture()])
            prompts_before = canonical(p.records())
            scored = evaluate(directory)
            self.assertEqual(scored['complete_paired_cases'], [0])
            self.assertEqual({r['sum_action_regret_PRIVATE'] for r in scored['cases']},
                             {scored['cases'][0]['sum_action_regret_PRIVATE']})
            self.assertEqual(canonical(p.records()), prompts_before)
            self.assertNotIn('q_PRIVATE', prompts_before)

    def test_unknown_submission_pauses_all_other_assignments(self):
        class LostSubmission(ScriptedBackend):
            def submit(self, call):
                self.submissions += 1
                raise TimeoutError()
        with tempfile.TemporaryDirectory() as directory:
            backend = LostSubmission()
            p = JournaledProvider(Path(directory) / 'provider', backend)
            result = run_assignments(directory, p, [fixture()])
            self.assertEqual(result['halt']['type'], 'UncertainSubmission')
            self.assertEqual(result['planned_assignments'], 3)
            self.assertEqual(result['completed_assignments'], 0)
            self.assertEqual(backend.submissions, 1)


if __name__ == '__main__':
    unittest.main()
