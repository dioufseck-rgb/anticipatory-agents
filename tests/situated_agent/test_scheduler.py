from copy import deepcopy
from math import inf
import unittest

from pypdevs.DEVS import AtomicDEVS, CoupledDEVS
from pypdevs.simulator import Simulator
from studies.situated_agent.scheduler import PhasedAgent


class Reports(AtomicDEVS):
    def __init__(self, events):
        super().__init__('reports')
        self.events = events
        self.out = self.addOutPort('out')
        self.state = {'index': 0, 'now': 0}

    def timeAdvance(self):
        i = self.state['index']
        return self.events[i][0] - self.state['now'] if i < len(self.events) else inf

    def outputFnc(self):
        report = self.events[self.state['index']][1]
        return {self.out: [deepcopy(report)]} if report is not None else {}

    def intTransition(self):
        self.state['now'] = self.events[self.state['index']][0]
        self.state['index'] += 1
        return self.state


class AdmissionSink(AtomicDEVS):
    """Reports and proposals in the same bag: update version before admission."""
    def __init__(self):
        super().__init__('sink')
        self.reports = self.addInPort('reports')
        self.actions = self.addInPort('actions')
        self.state = {'now': 0, 'version': 0, 'accepted': [], 'rejected': [], 'reports': []}

    def timeAdvance(self): return inf
    def outputFnc(self): return {}

    def extTransition(self, inputs):
        self.state['now'] += self.elapsed
        for report in inputs.get(self.reports, []):
            self.state['version'] += 1
            self.state['reports'].append((self.state['now'], deepcopy(report)))
        for proposal in inputs.get(self.actions, []):
            dest = 'accepted' if proposal['observation_version'] == self.state['version'] else 'rejected'
            self.state[dest].append((self.state['now'], deepcopy(proposal)))
        return self.state


class Network(CoupledDEVS):
    def __init__(self, agent, events):
        super().__init__('network')
        self.agent = self.addSubModel(agent)
        self.source = self.addSubModel(Reports(events))
        self.sink = self.addSubModel(AdmissionSink())
        self.connectPorts(self.source.out, self.agent.reports_in)
        self.connectPorts(self.source.out, self.sink.reports)
        self.connectPorts(self.agent.proposals_out, self.sink.actions)


def event(at, **values):
    return {'event_time': at, 'received_time': at, 'values': values}


def mapper(report, state):
    return {**state, **report['values']}


def run(agent, events, until=20):
    model = Network(agent, events)
    sim = Simulator(model)
    sim.setClassicDEVS(False)
    sim.loglevel = None
    sim.setTerminationTime(until)
    sim.simulate()
    return model


def starts(agent):
    return [x['time'] for x in agent.state['history'] if x['event'] == 'decision_start']


class SchedulerTests(unittest.TestCase):
    def test_report_at_initial_wake_is_mapped_before_one_decision(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': s['value'], 'passivate': True})
        m = run(a, [(0, event(0, value='fresh'))])
        self.assertEqual(starts(a), [0])
        self.assertEqual(m.sink.state['accepted'][0][1]['action'], 'fresh')
        self.assertEqual(m.sink.state['accepted'][0][1]['observation_version'], 1)
        self.assertEqual(a.state['active_plan'], 'fresh')

    def test_same_time_report_and_model_wake(self):
        def decide(now, s):
            return {'action': 'start' if s['ready'] else None,
                    'next_time': None if s['ready'] else 4, 'passivate': s['ready']}
        a = PhasedAgent(assimilate=mapper, decide=decide, wake_policy='model_timed')
        m = run(a, [(0, event(0, ready=False)), (4, event(4, ready=True))])
        self.assertEqual(starts(a), [0, 4])
        self.assertEqual([x[0] for x in m.sink.state['accepted']], [4])
        self.assertEqual(m.sink.state['accepted'][0][1]['observation_version'], 2)

    def test_world_events_continue_during_computation_and_valid_result_rebinds(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': 'start', 'passivate': True},
                        delay=3, revalidate=lambda result, state: state['ready'])
        m = run(a, [(0, event(0, ready=False)), (1, event(1, ready=False)), (2, event(2, ready=True))])
        self.assertEqual([t for t, _ in m.sink.state['reports']], [0, 1, 2])
        self.assertEqual(starts(a), [0])
        self.assertEqual(m.sink.state['accepted'][0][0], 3)
        self.assertEqual(m.sink.state['accepted'][0][1]['observation_version'], 3)

    def test_report_exactly_at_computation_completion_precedes_proposal(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': 'start', 'passivate': True},
                        delay=3, revalidate=lambda result, state: state['ready'])
        m = run(a, [(0, event(0, ready=False)), (3, event(3, ready=True))])
        self.assertEqual(starts(a), [0])
        self.assertEqual(m.sink.state['accepted'][0][0], 3)
        self.assertEqual(m.sink.state['accepted'][0][1]['observation_version'], 2)
        self.assertFalse(m.sink.state['rejected'])

    def test_unvalidated_stale_result_restarts_and_retains_elapsed_cost(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': s['value'], 'passivate': True}, delay=3)
        m = run(a, [(0, event(0, value='old')), (2, event(2, value='new'))])
        self.assertEqual(starts(a), [0, 3])
        self.assertEqual(m.sink.state['accepted'][0][0], 6)
        self.assertEqual(m.sink.state['accepted'][0][1]['action'], 'new')
        self.assertEqual(a.state['wake_count'], 2)

    def test_periodic_cadence_not_reset_by_report(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': None}, wake_policy='periodic', period=5)
        run(a, [(0, event(0)), (2, event(2))], until=10.5)
        self.assertEqual(starts(a), [0, 2, 5, 10])

    def test_model_timer_and_rule_timer_have_identical_execution(self):
        def decide(now, state):
            return {'action': 'start' if now == 5 else None, 'next_time': 5 if now < 5 else None, 'passivate': now == 5}
        model = PhasedAgent(assimilate=mapper, decide=decide, wake_policy='model_timed')
        rule = PhasedAgent(assimilate=mapper, decide=decide, wake_policy='rule_timer', timer=lambda now, s: 5 if now < 5 else None)
        x = run(model, [(0, event(0))]); y = run(rule, [(0, event(0))])
        self.assertEqual(starts(model), [0, 5])
        self.assertEqual(starts(model), starts(rule))
        self.assertEqual(x.sink.state['accepted'], y.sink.state['accepted'])

    def test_passivation_until_new_report(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': 'x', 'passivate': True}, wake_policy='periodic', period=1)
        run(a, [(0, event(0)), (5, event(5))])
        self.assertEqual(starts(a), [0, 5])

    def test_output_and_time_advance_are_pure(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': ['start']})
        a.intTransition(); a.intTransition()
        before = deepcopy(a.state)
        for _ in range(4):
            self.assertEqual(a.timeAdvance(), 0)
            a.outputFnc()[a.proposals_out][0]['action'].append('mutated')
        self.assertEqual(a.state, before)

    def test_late_superdense_report_cannot_retract_output_but_sink_rejects_it(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': s['value'], 'passivate': True})
        m = run(a, [(0, event(0, value='old')), (0, None), (0, event(0, value='new'))])
        self.assertEqual(len(m.sink.state['rejected']), 1)
        self.assertEqual(m.sink.state['rejected'][0][1]['action'], 'old')
        self.assertEqual(m.sink.state['accepted'][0][1]['action'], 'new')
        self.assertTrue(any(r['event'] == 'proposal_invalidated_after_emit' for r in a.state['history']))

    def test_zero_delay_rejection_does_not_zeno(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': 'x'},
                        revalidate=lambda result, state: False)
        m = run(a, [(0, event(0))])
        self.assertEqual(starts(a), [0, 0])
        self.assertFalse(m.sink.state['accepted'])
        self.assertEqual(a.state['phase'], 'idle')
        self.assertEqual(a.timeAdvance(), inf)

    def test_late_report_keeps_event_and_delivery_times_distinct(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': None}, initial_wake=None)
        run(a, [(5, {'event_time': 2, 'received_time': 5, 'values': {}})])
        row = next(r for r in a.state['history'] if r['event'] == 'report')
        self.assertEqual((row['event_time'], row['received_time']), (2, 5))
        self.assertEqual(starts(a), [5])

    def test_expired_model_timer_forces_one_immediate_replan(self):
        def decide(now, state):
            return {'action': None, 'next_time': 1} if now == 0 else {'action': 'start', 'passivate': True}
        a = PhasedAgent(assimilate=mapper, decide=decide, wake_policy='model_timed', delay=2)
        m = run(a, [(0, event(0))])
        self.assertEqual(starts(a), [0, 2])
        self.assertEqual(m.sink.state['accepted'][0][0], 4)
        self.assertEqual(a.timeAdvance(), inf)
        self.assertTrue(any(r['event'] == 'expired_wake' for r in a.state['history']))
        self.assertTrue(any(r['event'] == 'forced_replan' for r in a.state['history']))
        with self.assertRaises(ValueError):
            bad = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': None, 'next_time': now}, wake_policy='model_timed')
            bad.intTransition()


    def test_repeated_expired_rule_timer_is_bounded(self):
        a = PhasedAgent(assimilate=mapper, decide=lambda now, s: {'action': None},
                        wake_policy='rule_timer', timer=lambda now, state: now)
        run(a, [(0, event(0))])
        self.assertEqual(starts(a), [0, 0])
        self.assertEqual(a.timeAdvance(), inf)
        self.assertTrue(any(r.get('reason') == 'expired_timer_retry_limit' for r in a.state['history']))

    def test_expired_timer_recovers_in_silent_physical_world(self):
        from studies.situated_agent.clock_case import ClockCase, run_case
        row = run_case(ClockCase('expired', 3, 1, 0, 1, False, 0, 2, 32), 'model_timed', retain_trace=True)
        self.assertEqual(row['status'], 'completed')
        self.assertEqual((row['started_at'], row['completion'], row['wakeups']), (4, 5, 2))
        self.assertEqual(row['operating_cost'], 1)
