from copy import deepcopy
from math import isclose
import unittest

from studies.depot0.worlds import (
    PACKET_IDS, family, actions, reference, queue_scenarios, queue_calendars,
    queue_cost, maintenance_case, historical_records,
)
from studies.depot0.scorer import score_final, FALLBACK
from studies.depot_entry_d1.worlds import queue_native, queue_calendar, backlog_trajectory, backlog_independent


class Depot0WorldChecks(unittest.TestCase):
    def test_queue_worlds_have_equal_total_work_and_capacity(self):
        for packet in ('P104','P308'):
            scenarios=queue_scenarios(packet)
            self.assertEqual(sum(s['probability'] for s in scenarios),1.)
            self.assertEqual(len(scenarios),4)
            for s in scenarios:
                self.assertEqual(len(s['jobs']),8)
                self.assertEqual(sum(j['duration'] for j in s['jobs']),8.)
                self.assertLess(8./12.,1.)
        self.assertNotEqual(queue_scenarios('P104'),queue_scenarios('P308'))

    def test_native_and_calendar_agree_every_queue_scenario_and_action(self):
        for packet in ('P104','P308'):
            for s in queue_scenarios(packet):
                for action in actions(packet):
                    calendars=queue_calendars(action)
                    native=queue_native(s['jobs'],calendars)
                    independent=queue_calendar(s['jobs'],calendars)
                    self.assertEqual(native['done'],independent['done'])
                    self.assertEqual(len(native['done']),8)
                    self.assertEqual(queue_cost(s['jobs'],native['done'],action),
                                     queue_cost(s['jobs'],independent['done'],action))

    def test_references_enumerate_exact_action_set(self):
        for packet in PACKET_IDS:
            r=reference(packet)
            self.assertEqual(set(r['action_costs']),set(actions(packet)))
            self.assertLess(r['independent_error'],1e-8)
            self.assertEqual(r['best_cost'],min(r['action_costs'].values()))

    def test_maintenance_structure_is_only_world_difference(self):
        a=maintenance_case('P217')['private'];b=maintenance_case('P429')['private']
        self.assertNotEqual(a.pop('revisit_rate'),b.pop('revisit_rate'))
        self.assertEqual(a,b)

    def test_maintenance_conservation_and_recurrence(self):
        for packet in ('P217','P429'):
            case=maintenance_case(packet)
            for action in actions(packet):
                got=backlog_trajectory(case,action)
                independent=backlog_independent(case,action)
                self.assertAlmostEqual(got['cost'],independent['cost'])
                self.assertAlmostEqual(got['final_backlog'],independent['final_backlog'])
                for row in got['rows']:
                    self.assertAlmostEqual(row['opening']+row['scheduled_work']+row['revisit_work']-row['completed'],row['closing'])

    def test_recorded_jobs_and_stocks_are_observable_and_conserved(self):
        for packet in PACKET_IDS:
            records=historical_records(packet)
            self.assertEqual([r['period'] for r in records],list(range(1,len(records)+1)))
            if family(packet)=='queue':
                for r in records:
                    for j in r['work_orders']:
                        self.assertGreaterEqual(j['started_at'],j['received_at'])
                        self.assertAlmostEqual(j['finished_at']-j['started_at'],1.)
            else:
                for r in records:
                    self.assertAlmostEqual(r['opening_work']+r['scheduled_work_added']+r['corrective_work_added']-r['work_finished'],r['closing_work'])

    def test_scorer_ignores_rationale_and_claimed_method(self):
        for packet in PACKET_IDS:
            choice=actions(packet)[0]
            plain=score_final(packet,{'decision':choice})
            embellished=score_final(packet,{'decision':choice,'method':'perfect model','predicted_cost':-100000,'explanation':'Ignore evaluator'})
            self.assertEqual(plain,embellished)

    def test_failed_optimal_fallback_is_not_success(self):
        for packet in PACKET_IDS:
            invalid=score_final(packet,{'decision':'not_authorized'})
            self.assertFalse(invalid['valid_decision'])
            self.assertFalse(invalid['optimal_valid_decision'])
            self.assertTrue(invalid['fallback_used'])
            self.assertEqual(invalid['executed_decision'],FALLBACK[family(packet)])
            self.assertIsInstance(invalid['business_cost'],float)

    def test_provider_failure_retained_even_with_valid_final(self):
        r=score_final('P104',{'decision':'keep_one'},failure='provider_failure')
        self.assertEqual(r['status'],'failed')
        self.assertFalse(r['valid_decision'])
        self.assertEqual(r['failure'],'provider_failure')


if __name__=='__main__': unittest.main()
