"""Public evidence, candidate-lock and qualification contract checks."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from studies.depot2_rebuild.world import initial_state, default_law, step
from studies.model_adequacy import candidate_world
from studies.model_adequacy.contracts import digest, linear_model, validate_model, validate_frame, public_frame, make_packet, repair_kind
from studies.model_adequacy.qualification import exposures, qualify, GateConfig, semantic_checks
from studies.model_adequacy.runner import AdequacyBroker, Ledger, call_endpoint, forecast_score
from studies.model_adequacy.rehearsal import challenge_state

def build_traces():
    state = initial_state()
    frames = []
    for _ in range(20):
        before = deepcopy(state)
        state, r = step(state, (48, 4), default_law(), 1650000)
        frames.append(public_frame(before, (48, 4), r, state))
    return frames

def model():
    return linear_model(default_law())

def proposal(m, ids=()):
    return dict(intent='revise', reason='test', evidence_record_ids=list(ids), candidate_model=m)

class ModelAdequacyContracts(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.traces = build_traces()

    def test_aggregate_score_cannot_improve_by_inflating_forecast_variance(self):
        frame = self.traces[0]
        names = ('ordinary_count', 'corrective_count', 'productive_work', 'end_jobs', 'cost')
        receipt = {'issued_at_week': frame['record']['week'], 'before_hash': digest(frame['before']),
            'action': frame['action'], 'summary': {k: {'mean': float(frame['record'][k]) + 1.,
                'variance': 1.} for k in names}}
        inflated = deepcopy(receipt)
        for values in inflated['summary'].values():
            values['variance'] = 1e9
        first = forecast_score([receipt], [frame])
        self.assertAlmostEqual(first, (1. + 1. + .25 + 1. + .0001) / 5.)
        self.assertEqual(first, forecast_score([inflated], [frame]))

    def test_scalar_only_candidate_still_awaits_preissued_prediction_gate(self):
        candidate = model()
        candidate['law']['arrival_rate'] = 6.
        with patch('studies.model_adequacy.qualification.semantic_checks', return_value={'status': 'passed'}), \
                patch('studies.model_adequacy.qualification.action_sensitivity', return_value={'material': True}):
            receipt = qualify(model(), candidate, self.traces, 20,
                lock_week=12, candidate_hash=digest(candidate))
        self.assertFalse(receipt['hazard_changed'])
        self.assertEqual(receipt['status'], 'AWAIT_PREISSUED_FORECAST_CHECK')
        self.assertFalse(receipt['realized_value_used'])

    def test_scalar_adoption_requires_precommitted_forecast_improvement(self):
        # Isolate broker gate mechanics; mocked scores are not efficacy evidence.
        candidate = model()
        candidate['law']['arrival_rate'] = 6.
        def forecast_receipt(m, state, action, n):
            return {'model_hash': digest(m), 'before_hash': digest(state),
                'action': list(action), 'issued_at_week': state['week']}
        for improvement, expected in ((.005, 'REJECT_PREQUENTIAL'),
                (.02, 'QUALIFIED_FOR_BOUNDED_ADOPTION')):
            with self.subTest(improvement=improvement):
                broker = AdequacyBroker(self.traces[11]['after'], self.traces[:12], model())
                broker.submit(proposal(candidate))
                with patch('studies.model_adequacy.runner.forecast', side_effect=forecast_receipt), \
                        patch('studies.model_adequacy.runner.qualify', return_value={
                            'status': 'AWAIT_PREISSUED_FORECAST_CHECK', 'hazard_changed': False}), \
                        patch('studies.model_adequacy.runner.forecast_score', side_effect=(1., 1. - improvement)):
                    for frame in self.traces[12:]:
                        broker.before_action(frame['action'])
                        receipt = broker.observe(frame['after'], frame['record'])
                self.assertEqual(receipt['status'], expected)
                self.assertEqual(broker.model, candidate if improvement == .02 else model())
                self.assertTrue(broker.ledger.verify())

    def test_validation_rejects_forecast_model_hash_tampering(self):
        broker = AdequacyBroker(self.traces[11]['after'], self.traces[:12], model())
        broker.submit(proposal(model()))
        with patch('studies.model_adequacy.runner.forecast', side_effect=lambda m, state, action, n:
                {'model_hash': digest(m), 'before_hash': digest(state), 'action': list(action), 'issued_at_week': state['week']}):
            frame = self.traces[12]
            broker.before_action(frame['action'])
            broker.observe(frame['after'], frame['record'])
        broker.pending['forecasts'][0][1]['model_hash'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'Forecast model changed'):
            broker._qualify_pending()

    def test_revising_after_an_outcome_restarts_on_entirely_new_evidence(self):
        broker = AdequacyBroker(self.traces[11]['after'], self.traces[:12], model())
        broker.submit(proposal(model()))
        broker.before_action(self.traces[12]['action'])
        broker.observe(self.traces[12]['after'], self.traces[12]['record'])
        candidate = model()
        candidate['hazard']['args'][0]['const'] = .015
        candidate['evidence_record_ids'] = [f['record_id'] for f in self.traces[:13]]
        restarted = broker.submit(proposal(candidate))
        self.assertEqual(restarted['earliest_qualification_week'], 21)
        self.assertEqual(broker.pending['locked_at_week'], 13)
        self.assertEqual(broker.pending['validation'], [])
        self.assertEqual(len(broker.pending['training']), 13)
        for frame in self.traces[13:20]:
            broker.before_action(frame['action'])
            self.assertIsNone(broker.observe(frame['after'], frame['record']))
        self.assertEqual(len(broker.pending['validation']), 7)
        self.assertEqual(broker.model, model())
        self.assertFalse(broker.completed_qualifications)
        self.assertTrue(broker.ledger.verify())

    def test_ast_rejects_code_hidden_variables_and_invalid_values(self):
        for ast in [{'python': 'open(secret)'}, {'var': 'hidden_law'}, {'const': float('nan')}, {'op': 'exec', 'args': [{}, {}]}, {'const': True}, {'op': 'add', 'args': [{'const': 1}]}]:
            with self.subTest(ast=ast):
                m = model()
                m['hazard'] = ast
                with self.assertRaises(ValueError):
                    validate_model(m)

    def test_candidate_native_adapter_matches_frozen_native(self):
        for extra in [0.0, 0.35]:
            with self.subTest(extra=extra):
                state = challenge_state()
                law = default_law()
                law['failure_extra'] = extra
                m = model()
                if extra:
                    m['hazard'] = {'op': 'add', 'args': [m['hazard'], {'op': 'mul', 'args': [{'const': extra}, {'op': 'ge', 'args': [{'var': 'age_days'}, {'const': 1.75}]}]}]}
                for seed in (1650010, 1650011):
                    a, b = step(state, (48, 4), law, seed)
                    x, y = candidate_world.step(state, (48, 4), m, seed)
                    assert a == x and b == y
                assert semantic_checks(m, [state])['status'] == 'passed'

    def test_public_schema_strips_nested_secrets_at_boundary(self):
        traces = self.traces
        f = deepcopy(traces[0])
        r = f['record']
        r['hidden_seed'] = 77
        r['cost_components']['onset'] = 48
        r['arrivals'][0]['last_failure_week'] = 0
        r['arrivals'][0]['hidden_law'] = {'x': 4}
        f['after']['jobs'][0]['hidden_law'] = {'x': 4}
        public = public_frame(f['before'], f['action'], r, f['after'])
        validate_frame(public)
        serialized = json.dumps(public)
        for forbidden in ('hidden_seed', 'onset', 'last_failure_week', 'hidden_law'):
            assert forbidden not in serialized

    def test_public_schema_rejects_nested_objects_in_scalar_slots(self):
        traces = self.traces
        for field, value in [('cost', {'secret': 3}), ('busy_hours', [1]), ('ordinary_count', True), ('pm_exposure', float('inf'))]:
            with self.subTest(field=field, value=value):
                f = deepcopy(traces[0])
                f['record'][field] = value
                with self.assertRaises(ValueError):
                    validate_frame(f)

    def test_public_schema_rejects_nested_extra_and_boolean_availability(self):
        traces = self.traces
        f = deepcopy(traces[0])
        f['record']['cost_components']['secret'] = 1
        with self.assertRaises(ValueError):
            validate_frame(f)
        f = deepcopy(traces[0])
        f['available_at_week'] = True
        with self.assertRaises(ValueError):
            validate_frame(f)

    def test_exposure_reconstruction_uses_only_public_events(self):
        state = challenge_state()
        law = default_law()
        law['failure_extra'] = 0.35
        after, r = step(state, (48, 4), law, 1650020)
        f = public_frame(state, (48, 4), r, after)
        xs = exposures([f])
        self.assertAlmostEqual(sum((x['age_days'] for x in xs)), r['pm_exposure'])
        assert sum((x['event'] for x in xs)) == r['corrective_count']

    def test_packet_and_capabilities_have_no_evaluator_access(self):
        traces = self.traces
        broker = AdequacyBroker(traces[11]['after'], traces[:12], model())
        packet = broker.packet()
        for key in ('onset', 'mechanism', 'operating_seed', 'schedule', 'condition', 'future_cost'):
            assert key not in json.dumps(packet)
        for op in ('read_file', 'shell', 'network', 'get_truth', 'get_schedule'):
            with self.assertRaises(PermissionError):
                broker.request(op, {'path': '/secret'})
        with self.assertRaises(ValueError):
            broker.request('request_public_window', {'start_week': 12, 'end_week': 13})
        assert len(broker.request('request_public_window', {'start_week': 0, 'end_week': 11})) == 12

    def test_packet_rejects_future_record_and_future_state(self):
        traces = self.traces
        with self.assertRaises(ValueError):
            make_packet(traces[10]['after'], traces[:12], model())
        bad = deepcopy(traces[11]['after'])
        bad['cost'] += 1
        with self.assertRaises(ValueError):
            make_packet(bad, traces[:12], model())

    def test_retrospective_only_qualification_is_rejected(self):
        traces = self.traces
        with self.assertRaises(ValueError):
            qualify(model(), model(), traces, 20)
        with self.assertRaises(ValueError):
            qualify(model(), model(), traces, 20, lock_week=13, candidate_hash=digest(model()))

    def test_validation_evidence_cannot_construct_candidate(self):
        traces = self.traces
        m = model()
        m['evidence_record_ids'] = ['record-0019']
        r = qualify(model(), m, traces, 20, lock_week=12, candidate_hash=digest(m))
        assert r['status'] == 'REJECT_EVIDENCE_LEAK'

    def test_null_guarded_trace_abstains(self):
        traces = self.traces
        r = qualify(model(), model(), traces, 20, lock_week=12, candidate_hash=digest(model()))
        assert r['status'] == 'INSUFFICIENT_EVIDENCE'
        assert r['realized_value_used'] is False

    def test_broker_requires_preissued_outcome_and_locks_candidate(self):
        traces = self.traces
        broker = AdequacyBroker(traces[11]['after'], traces[:12], model())
        m = model()
        m['evidence_record_ids'] = [f['record_id'] for f in traces[:12]]
        lock = broker.submit(proposal(m))
        assert lock['earliest_qualification_week'] == 20
        with self.assertRaises(ValueError):
            broker.observe(traces[12]['after'], traces[12]['record'])
        broker.before_action((48, 4))
        with self.assertRaises(ValueError):
            broker.submit(proposal(m))
        broker.observe(traces[12]['after'], traces[12]['record'])
        assert len(broker.pending['validation']) == 1 and broker.model == model()
        broker.pending['candidate']['law']['arrival_rate'] += 1
        with self.assertRaises(ValueError):
            broker._qualify_pending()

    def test_full_prequential_path_and_ledger(self):
        traces = self.traces
        broker = AdequacyBroker(traces[11]['after'], traces[:12], model())
        broker.submit(proposal(model()))
        for f in traces[12:]:
            broker.before_action(f['action'])
            receipt = broker.observe(f['after'], f['record'])
        assert receipt['prequential_validation'] and receipt['status'] == 'INSUFFICIENT_EVIDENCE'
        assert broker.pending is None and broker.ledger.verify()
        events = broker.ledger.events
        assert [e['event'] for e in events].count('FORECAST_ISSUED') == 8
        assert not any((e['event'] == 'ADOPT_MODEL' for e in events))

    def test_forecast_scoring_rejects_misalignment(self):
        traces = self.traces
        with self.assertRaises(ValueError):
            forecast_score([], traces[:1])

    def test_data_only_endpoint_and_fallback_cancel(self):
        traces = self.traces
        broker = AdequacyBroker(traces[11]['after'], traces[:12], model())

        def endpoint(packet):
            assert isinstance(packet, str) and json.loads(packet)['decision_week'] == 12
            return json.dumps(proposal(model()))
        assert call_endpoint(endpoint, broker)['status'] == 'LOCKED_PENDING_VALIDATION'
        assert broker.submit(dict(intent='fallback', reason='abstain', evidence_record_ids=[], candidate_model=None))['action'] == [48, 4]
        assert broker.pending is None

    def test_ledger_detects_mutation(self):
        ledger = Ledger()
        ledger.append('INVESTIGATE', 0, cost=1)
        assert ledger.verify()
        ledger.events[0]['cost'] = 0
        with self.assertRaises(ValueError):
            ledger.verify()

    def test_parameter_versus_structural_classification(self):
        a = model()
        b = deepcopy(a)
        b['hazard']['args'][0]['const'] = 0.02
        assert repair_kind(a, b) == 'parameter_repair'
        b['hazard'] = {'op': 'max', 'args': [b['hazard'], {'const': 0.1}]}
        assert repair_kind(a, b) == 'structural_hazard_revision'
if __name__ == '__main__':
    unittest.main()
