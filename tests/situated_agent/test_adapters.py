from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from studies.experiment_design_ed1 import policy, service
from studies.model_lifetime_l1 import lifecycle
from studies.workshop_b2 import reference
from studies.workshop_b2.spec import fixture
from studies.situated_agent.adapters import B2ModelAdapter, ED1KernelAdapter, L1ModelStoreAdapter
from studies.situated_agent.contracts import ModelEvent, SituatedModel
from studies.situated_agent.decision import ComputedDecider, FixedExperimentDesigner, IncompleteEvidence

ROOT = Path(__file__).resolve().parents[2]


def stable(response):
    response = deepcopy(response)
    response.pop('wall_seconds', None)
    response.pop('cpu_seconds', None)
    return response


class AdapterTests(unittest.TestCase):
    def test_b2_clone_uses_native_transitions_and_preserves_locked_work(self):
        state = reference.advance(fixture(), ['start', 0, 'A'], 2, {})
        before = deepcopy(state)
        model = B2ModelAdapter(state, outcomes={'A': 'fail'})
        self.assertIsInstance(model, SituatedModel)
        model.inject(ModelEvent('action', {'action': 'start:B'}))
        expected = reference.advance(before, ['start', 1, 'B'], before['now'], {'A': 'fail'})
        self.assertEqual(model.observe(), expected)
        self.assertEqual(model.advance(5), reference.advance(expected, None, 5, {'A': 'fail'}))
        self.assertEqual(state, before)
        returned = model.observe(); returned['now'] = 100
        self.assertEqual(model.observe()['now'], 5)
        with self.assertRaises(ValueError):
            model.inject(ModelEvent('report', {'some_report': 'clear'}))

    def test_adapter_query_parity_on_12_archived_ed1_initial_states(self):
        freeze = json.loads((ROOT/'results/ed1/live/development_freeze.json').read_text())
        self.assertEqual(len(freeze['snapshots']), 12)
        for i, state in enumerate(freeze['snapshots']):
            seed = freeze['planning_seed_start_PRIVATE'] + i
            kernel = ED1KernelAdapter(state, planning_seed=seed, work_limit=512)
            direct = service.ExperimentService(state, planning_seed=seed, work_limit=512)
            request = FixedExperimentDesigner(replications=2).design(kernel)
            self.assertEqual(stable(kernel.submit(request)), stable(direct.submit(request.to_ed1())))
            row = asdict(kernel.trace[-1])
            self.assertEqual(row['model_version'], service.MODEL_VERSION)
            self.assertTrue(row['source_hashes'])
            json.dumps(row)

    def test_no_world_draws_or_state_alias_leak_into_planning(self):
        state = fixture()
        outcomes = {'A': 'fail'}
        model = B2ModelAdapter(state, outcomes=outcomes)
        outcomes['A'] = 'pass'
        model.inject(ModelEvent('action', {'action': 'start:A'}))
        model.advance(5)
        model.inject(ModelEvent('action', {'action': 'inspect:A'}))
        result = model.advance(6)
        self.assertEqual(result['machines'][0]['phase'], 'rework')
        self.assertEqual(set(model.observe()), {'now', 'jobs', 'done', 'machines'})
        with self.assertRaises(TypeError):
            ED1KernelAdapter(state, planning_seed=1, world_seed=2)
        with self.assertRaises(ValueError):
            ED1KernelAdapter({**state, 'hidden_outcomes': outcomes}, planning_seed=1)
        a, b = [ED1KernelAdapter(state, planning_seed=123) for _ in range(2)]
        self.assertEqual(stable(a.submit(FixedExperimentDesigner(1).design(a))),
                         stable(b.submit(FixedExperimentDesigner(1).design(b))))

    def test_existing_ed1_controller_accepts_adapter_without_behavior_change(self):
        from studies.experiment_design_ed1.controller import Controller, ScriptedBackend
        from studies.experiment_design_ed1.provider import JournaledProvider
        from studies.experiment_design_ed1.run import run_episode
        with tempfile.TemporaryDirectory() as tmp:
            results = []
            for i, factory in enumerate((service.ExperimentService, ED1KernelAdapter)):
                provider = JournaledProvider(Path(tmp)/str(i), ScriptedBackend(), max_usd=0)
                controller = Controller(provider, 'F', service_factory=factory)
                results.append(run_episode(controller, fixture(), assignment_id='parity/F',
                                           world_seed=52, planning_seed=63, case_index=0))
            self.assertEqual(results[0]['final_state'], results[1]['final_state'])
            self.assertEqual(results[0]['steps'], results[1]['steps'])
            self.assertEqual(results[0]['status'], 'completed')

    def test_l1_admission_parity_and_load_once_reuse(self):
        source = ROOT/'results/l1/live-001/built_model.py'
        digest = sha256(source.read_bytes()).hexdigest()
        review = {'source_sha256': digest, 'transition_derived': True,
                  'reviewer': 'fixture', 'notes': 'published L1 artifact'}
        with tempfile.TemporaryDirectory() as tmp:
            args = dict(origin='supplied', source_review=review, trusted_code=True)
            a = L1ModelStoreAdapter.admit(source, Path(tmp)/'adapter', **args)
            b = lifecycle.admit(source, Path(tmp)/'direct', **args)
            a.pop('validation_seconds'); b.pop('validation_seconds')
            self.assertEqual(a, b)
            self.assertEqual(a['status'], 'admitted')
            store = L1ModelStoreAdapter(Path(tmp)/'adapter', trusted_code=True)
            for seed in range(2):
                kernel = store.service(fixture(), planning_seed=seed)
                direct = store.model.service(fixture(), planning_seed=seed, work_limit=100000)
                request = FixedExperimentDesigner(2).design(kernel)
                self.assertEqual(stable(kernel.submit(request)), stable(direct.submit(request.to_ed1())))
            self.assertEqual(store.model.loads, 1)
            self.assertIn(('admitted_model.py', digest), store.source_hashes)
            model = store.new_model(fixture())
            model.inject(ModelEvent('action', {'action': 'start:A'}))
            self.assertEqual(model.advance(2), reference.advance(fixture(), ['start', 0, 'A'], 2, {}))


class ComputedTests(unittest.TestCase):
    def test_complete_futures_and_stable_tie_break(self):
        state = fixture()
        for p in state['jobs'].values(): p['weight'] = 0
        kernel = ED1KernelAdapter(state, planning_seed=4)
        decision = ComputedDecider(FixedExperimentDesigner(4), strict=True).decide(state, kernel)
        self.assertEqual(decision.status, 'computed_complete_pairs')
        self.assertEqual(decision.action, 'start:A')
        self.assertEqual(decision.margin, 0)
        self.assertEqual(len(decision.scenario_ids), 4)
        self.assertEqual(decision.next_time, 1)  # new setup completion, not old release at 2
        self.assertEqual(kernel.snapshot, state)

    def test_partial_bundle_falls_back_without_using_subset_means(self):
        state = fixture(); kernel = ED1KernelAdapter(state, planning_seed=5, work_limit=1)
        decision = ComputedDecider().decide(state, kernel)
        self.assertEqual(decision.status, 'fallback_incomplete_evidence')
        self.assertEqual(decision.action, policy.fixed_rule(state, .3))
        self.assertEqual(decision.values, ())
        kernel = ED1KernelAdapter(state, planning_seed=5, work_limit=1)
        with self.assertRaises(IncompleteEvidence):
            ComputedDecider(strict=True).decide(state, kernel)

    def test_selector_uses_paths_not_summary_and_rejects_unequal_scenarios(self):
        state = fixture(); kernel = ED1KernelAdapter(state, planning_seed=5)
        decider = ComputedDecider(FixedExperimentDesigner(2), strict=True)
        request = decider.designer.design(kernel); response = kernel.submit(request)
        original = decider.select(state, kernel, request, response)
        response['summary'] = {'wait': {'completed_subset_mean': -999999}}
        self.assertEqual(decider.select(state, kernel, request, response), original)
        response['paths'][0]['planning_replication_id'] = 'unpaired'
        with self.assertRaises(IncompleteEvidence):
            decider.select(state, kernel, request, response)

    def test_lost_complete_replication_does_not_become_smaller_sample(self):
        state = fixture(); kernel = ED1KernelAdapter(state, planning_seed=7)
        decider = ComputedDecider(FixedExperimentDesigner(2), strict=True)
        request = decider.designer.design(kernel); response = kernel.submit(request)
        removed = response['paths'][0]['planning_replication_id']
        response['paths'] = [p for p in response['paths'] if p['planning_replication_id'] != removed]
        response['paired_complete_replications'].remove(removed)
        with self.assertRaises(IncompleteEvidence):
            decider.select(state, kernel, request, response)


class ComputedWorkshopBridgeTests(unittest.TestCase):
    def test_computed_episode_preserves_worksheet_and_matches_native_oracle(self):
        from studies.situated_agent.workshop_run import ComputedController, verify_actual_trace
        from studies.experiment_design_ed1.run import run_episode
        controller = ComputedController()
        result = run_episode(controller, fixture(), assignment_id='bridge/supplied',
                             world_seed=88, planning_seed=99, case_index=0,
                             initial_worksheet='Known constraints remain supplied.')
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['final_worksheet'], 'Known constraints remain supplied.')
        self.assertGreater(verify_actual_trace(fixture(), result), 0)
        self.assertTrue(all(d['computed_decision']['status'] == 'computed_complete_pairs' for d in result['decisions']))

    def test_supplied_and_built_choose_same_action_on_same_complete_futures(self):
        source = ROOT/'results/l1/live-001/built_model.py'
        review = json.loads((ROOT/'results/l1/live-001/admission.json').read_text())['source_review']
        with tempfile.TemporaryDirectory() as tmp:
            L1ModelStoreAdapter.admit(source, Path(tmp)/'artifact', origin='supplied',
                                     source_review=review, trusted_code=True)
            store = L1ModelStoreAdapter(Path(tmp)/'artifact', trusted_code=True)
            kernels = [ED1KernelAdapter(fixture(), planning_seed=731), store.service(fixture(), planning_seed=731)]
            decisions = [ComputedDecider(strict=True).decide(fixture(), k) for k in kernels]
            self.assertEqual(decisions[0].action, decisions[1].action)
            self.assertEqual(decisions[0].values, decisions[1].values)
            self.assertEqual(decisions[0].scenario_ids, decisions[1].scenario_ids)
