from copy import deepcopy
from math import inf
import unittest

from pypdevs.DEVS import AtomicDEVS, CoupledDEVS
from pypdevs.simulator import Simulator

from studies.situated_agent.scheduler import PhasedAgent
from studies.situated_agent.workshop_world import WorkshopWorld
from studies.workshop_b2 import oracle
from studies.workshop_b2.spec import initial, fixture, check


def job(**changes):
    return {**dict(release=0, setup=1, process=2, inspect=1, rework=2,
                   due=6, weight=3), **changes}


class Commands(AtomicDEVS):
    def __init__(self, commands):
        super().__init__('commands')
        self.commands = commands
        self.out = self.addOutPort('out')
        self.state = dict(now=0, index=0)

    def timeAdvance(self):
        i = self.state['index']
        return self.commands[i][0] - self.state['now'] if i < len(self.commands) else inf

    def outputFnc(self):
        _, action, version = self.commands[self.state['index']]
        return {self.out: [dict(action=action, observation_version=version)]}

    def intTransition(self):
        self.state['now'] = self.commands[self.state['index']][0]
        self.state['index'] += 1
        return self.state


class ReportLog(AtomicDEVS):
    def __init__(self):
        super().__init__('report_log')
        self.reports_in = self.addInPort('reports')
        self.state = {'now': 0, 'reports': []}

    def timeAdvance(self): return inf
    def outputFnc(self): return {}

    def extTransition(self, inputs):
        self.state['now'] += self.elapsed
        self.state['reports'].extend(deepcopy(inputs.get(self.reports_in, [])))
        return self.state


class Network(CoupledDEVS):
    def __init__(self, world, commands=(), agent=None):
        super().__init__('workshop_test_network')
        self.world = self.addSubModel(world)
        self.log = self.addSubModel(ReportLog())
        self.connectPorts(world.reports_out, self.log.reports_in)
        self.commands = self.addSubModel(Commands(commands))
        self.connectPorts(self.commands.out, world.actions_in)
        if agent is not None:
            self.agent = self.addSubModel(agent)
            self.connectPorts(world.reports_out, agent.reports_in)
            self.connectPorts(agent.proposals_out, world.actions_in)


def run(world, commands=(), agent=None):
    root = Network(world, commands, agent)
    sim = Simulator(root)
    sim.setClassicDEVS(False)
    sim.loglevel = None
    sim.setTerminationCondition(lambda clock, model: model.world.state['finished'])
    sim.simulate()
    return root


def assimilate(report, state):
    return deepcopy(report['values'])


def simple_decider(now, state):
    s = state['snapshot']
    if state['terminal']:
        return {'action': None, 'passivate': True}
    actions = oracle.legal(s)
    if not actions:
        return {'action': None}
    a = next((a for a in actions if a[0] == 'inspect'), actions[0])
    return {'action': 'start:' + a[2] if a[0] == 'start' else 'inspect:' + s['machines'][a[1]]['job']}


class WorkshopWorldTests(unittest.TestCase):
    def assert_oracle_trace(self, world, outcomes):
        previous = None
        for i, row in enumerate(world.state['trace']):
            self.assertEqual(row['seq'], i)
            if previous is not None:
                self.assertEqual(row['before'], previous)
            if row['kind'] in ('physical', 'action_committed'):
                action = row['native_action'] if row['kind'] == 'action_committed' else None
                expected = oracle.advance(row['before'], action, row['time'], outcomes)
                self.assertEqual(row['after'], expected)
            else:
                self.assertEqual(row['before'], row['after'])
            check(row['after'])
            previous = row['after']

    def test_native_first_failure_rework_and_final_pass(self):
        outcomes = {'A': 'fail'}
        world = WorkshopWorld(initial({'A': job()}), outcomes=outcomes)
        root = run(world, [(0, 'start:A', 1), (3.5, 'inspect:A', 4), (7, 'inspect:A', 7)])
        self.assertEqual(world.state['plant']['done'], {'A': 8})
        self.assertEqual(world.outcome()['operating_cost'], 6)
        self.assertEqual([r['kind'] for r in root.log.state['reports']],
                         ['initial', 'action_receipt', 'physical', 'physical', 'action_receipt',
                          'physical', 'physical', 'action_receipt', 'physical'])
        self.assert_oracle_trace(world, outcomes)
        observed = [(r['time'], r['observed_first_inspections']) for r in world.state['trace']
                    if r['observed_first_inspections']]
        self.assertEqual(observed, [(4.5, {'A': 'fail'})])

    def test_outcomes_private_until_inspection_finishes(self):
        world = WorkshopWorld(initial({'A': job()}), outcomes={'A': 'fail'})
        root = run(world, [(0, 'start:A', 1), (3.5, 'inspect:A', 4)])
        reports = root.log.state['reports']
        self.assertTrue(all(not r['values']['observed_first_inspections']
                            for r in reports if r['event_time'] < 4.5))
        self.assertTrue(all(r['values']['observed_first_inspections'] == {'A': 'fail'}
                            for r in reports if r['event_time'] >= 4.5))
        self.assertTrue(all('outcomes' not in str(r) for r in reports))

    def test_silent_readiness_preserves_shared_version_and_timed_action_legality(self):
        world = WorkshopWorld(initial({'A': job()}), outcomes={'A': 'fail'}, notify='readiness_silent')
        root = run(world, [(0, 'start:A', 1), (3, 'inspect:A', 3), (6, 'inspect:A', 5)])
        self.assertEqual(world.state['plant']['done'], {'A': 7})
        self.assertFalse(any(r['kind'] == 'action_rejected' for r in world.state['trace']))
        self.assertEqual([r['event_time'] for r in root.log.state['reports']], [0, 0, 1, 3, 4, 6, 7])
        silent = [r for r in world.state['trace'] if r['kind'] == 'physical' and r['time'] in (3, 6)]
        self.assertEqual([r['report_version'] for r in silent], [3, 5])
        self.assert_oracle_trace(world, {'A': 'fail'})

    def test_all_reported_same_timestamp_completion_rejects_old_version(self):
        world = WorkshopWorld(initial({'A': job()}), outcomes={'A': 'pass'})
        root = run(world, [(0, 'start:A', 1), (3, 'inspect:A', 3), (4, 'inspect:A', 5)])
        rejected = [r for r in world.state['trace'] if r['kind'] == 'action_rejected']
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]['reason'], 'stale_observation_version')
        self.assertEqual(rejected[0]['before']['machines'][0]['phase'], 'await_inspection')
        self.assertEqual(world.state['plant']['done'], {'A': 5})
        self.assertTrue(any(r['kind'] == 'rejection' for r in root.log.state['reports']))
        self.assert_oracle_trace(world, {'A': 'pass'})

    def test_shared_technician_and_nonpreemption(self):
        world = WorkshopWorld(initial({'A': job(setup=2), 'B': job()}), outcomes={})
        root = run(world, [(0, 'start:A', 1), (1, 'start:B', 2)])
        rejected = next(r for r in world.state['trace'] if r['kind'] == 'action_rejected')
        self.assertEqual(rejected['reason'], 'illegal_action')
        self.assertEqual(rejected['after']['machines'][0],
                         {'job': 'A', 'phase': 'setup', 'end': 2, 'inspections': 0})
        self.assertEqual(rejected['after']['machines'][1]['phase'], 'idle')
        self.assertTrue(any(r['kind'] == 'rejection' for r in root.log.state['reports']))
        self.assert_oracle_trace(world, {})

    def test_simultaneous_completion_bag_and_arrival_report(self):
        snapshot = initial({'A': job(), 'B': job(), 'C': job(release=2)})
        snapshot['machines'] = [dict(job=j, phase='process', end=2, inspections=0) for j in ('A', 'B')]
        world = WorkshopWorld(snapshot, outcomes={}, notify='readiness_silent', horizon=5)
        root = run(world)
        row = world.state['trace'][0]
        self.assertEqual(row['time'], 2)
        self.assertEqual(len(row['events']), 3)
        self.assertTrue(all(m['phase'] == 'await_inspection' for m in row['after']['machines']))
        self.assertEqual([r['event_time'] for r in root.log.state['reports']], [0, 2, 5])
        self.assert_oracle_trace(world, {})

    def test_horizon_retains_commitment_and_charges_unfinished_norm(self):
        world = WorkshopWorld(initial({'A': job(process=20, due=2, weight=3)}), outcomes={}, horizon=5)
        run(world, [(0, 'start:A', 1)])
        self.assertEqual(world.state['plant']['machines'][0]['phase'], 'process')
        self.assertEqual(world.state['plant']['machines'][0]['end'], 21)
        self.assertEqual(world.outcome(), dict(status='unfinished', completed_jobs=0,
                         unfinished_jobs=['A'], completed_tardiness=0, unfinished_lateness=9,
                         unfinished_penalty=100, operating_cost=109))
        self.assert_oracle_trace(world, {})

    def test_output_and_time_advance_are_pure_and_reports_are_copies(self):
        snapshot, outcomes = initial({'A': job()}), {'A': 'fail'}
        world = WorkshopWorld(snapshot, outcomes=outcomes)
        snapshot['jobs']['A']['process'] = 99
        outcomes['A'] = 'pass'
        before = deepcopy(world.state)
        for _ in range(3):
            self.assertEqual(world.timeAdvance(), 0)
            world.outputFnc()[world.reports_out][0]['values']['snapshot']['jobs']['A']['process'] = 123
        self.assertEqual(world.state, before)
        self.assertEqual(world._outcomes, {'A': 'fail'})

    def test_wait_has_no_receipt_or_physical_effect(self):
        world = WorkshopWorld(initial({'A': job()}), outcomes={}, horizon=2)
        root = run(world, [(0, None, 1), (1, 'wait', 1)])
        self.assertEqual([r['kind'] for r in root.log.state['reports']], ['initial', 'physical'])
        self.assertEqual([r['action_id'] for r in world.state['trace'] if r['kind'] == 'wait'], ['wait', 'wait'])
        self.assert_oracle_trace(world, {})

    def test_native_agent_uses_post_transition_report_at_inspection_wake(self):
        snapshot = initial({'A': job()})
        # A timer and the process completion coincide. The staged scheduler
        # must consume the new ready snapshot before charging its next decision.
        def decide(now, state):
            result = simple_decider(now, state)
            if result['action'] is None and not state['terminal'] and now < 3:
                result['next_time'] = 3
            return result
        agent = PhasedAgent(assimilate=assimilate, decide=decide,
                            wake_policy='model_timed', settle_reports=True)
        world = WorkshopWorld(snapshot, outcomes={'A': 'pass'})
        run(world, agent=agent)
        self.assertEqual(world.state['plant']['done'], {'A': 4})
        self.assertFalse(any(r['kind'] == 'action_rejected' for r in world.state['trace']))
        starts_at_three = [r for r in agent.state['history'] if r['event'] == 'decision_start' and r['time'] == 3]
        # One start chooses inspection and the second consumes its receipt.
        self.assertEqual(len(starts_at_three), 2)
        self.assert_oracle_trace(world, {'A': 'pass'})

    def test_native_agent_preserves_oracle_physics_over_outcome_combinations(self):
        for mask in range(8):
            outcomes = {j: 'fail' if mask & (1 << i) else 'pass' for i, j in enumerate('ABC')}
            with self.subTest(outcomes=outcomes):
                world = WorkshopWorld(fixture(), outcomes=outcomes)
                agent = PhasedAgent(assimilate=assimilate, decide=simple_decider, settle_reports=True)
                run(world, agent=agent)
                self.assertEqual(world.state['status'], 'completed')
                self.assert_oracle_trace(world, outcomes)
                self.assertFalse(any(r['kind'] == 'action_rejected' for r in world.state['trace']))

    def test_invalid_specification_rejected(self):
        with self.assertRaises(ValueError):
            WorkshopWorld(initial({'A': job(setup=0)}), outcomes={})
        with self.assertRaises(ValueError):
            WorkshopWorld(initial({'A': job()}), outcomes={'A': 'undecided'})


if __name__ == '__main__':
    unittest.main()
