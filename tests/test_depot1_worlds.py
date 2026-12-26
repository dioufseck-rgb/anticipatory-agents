from dataclasses import replace
import unittest

import numpy as np

from studies.depot1.worlds import (
    WorldConfig, draw_future, enumerate_plans, evaluate_plan, evaluate_plans,
    fixed_plan, independent_reference, settings, validate_plan,
)


class Depot1WorldTests(unittest.TestCase):
    def test_independent_fifo_matches_vector_calendar(self):
        grid = enumerate_plans()
        plans = [grid[i] for i in (0, 1, 7, 73, 628, 2190, 3000, 6559, 6560)]
        seeds = [103, 307, 911]
        for packet_id, config in settings().items():
            values = evaluate_plans(config, plans, seeds)
            for row, plan in enumerate(plans):
                for col, seed in enumerate(seeds):
                    with self.subTest(packet=packet_id,plan=row,seed=seed):
                        other = independent_reference(config, plan, seed)
                        for key in ('cost', 'delay_hours', 'terminal_maintenance_hours',
                                    'terminal_repair_hours', 'maintenance_completed_hours',
                                    'repair_work_received_hours', 'backlog_area_hours',
                                    'quarter_maintenance_hours', 'quarter_repair_hours'):
                            np.testing.assert_allclose(values[key][row, col], other[key], atol=1e-8, rtol=1e-12)
            np.testing.assert_allclose(values['quarter_accrued_delay_hours'].sum(axis=2), values['delay_hours'])

    def test_exact_calendar_closure_and_resume_hand_calculation(self):
        config = WorldConfig('test', 'test', due_hours=0, opening_maintenance_hours=0,
                             corrective_rate_per_deferred_hour=0)
        future = [[{'job':'A', 'kind':'ordinary', 'arrival':1., 'work_hours':5., 'mark':-1.}], [], [], []]
        plan = fixed_plan(36, 1)
        # Two hours at t=1..3, then three hours at t=5..8. Delay = 8-1.
        vector = evaluate_plans(config, [plan], [0], futures=[future])
        scalar = independent_reference(config, plan, 0, future=future)
        self.assertEqual(vector['delay_hours'][0,0],7)
        self.assertEqual(scalar['records'][0]['work_orders'][0]['finished_at'],8)
        self.assertEqual(vector['terminal_repair_hours'][0,0],0)
        self.assertEqual(vector['cost'][0,0],4*36*65+7*30)

    def test_booked_maintenance_and_repairs_really_share_one_technician(self):
        config = WorldConfig('test', 'test', due_hours=12, opening_maintenance_hours=0,
                             corrective_rate_per_deferred_hour=0)
        future = [[{'job':'A', 'kind':'ordinary', 'arrival':0.5, 'work_hours':1., 'mark':-1.}], [], [], []]
        maintained = independent_reference(config, fixed_plan(36,0), 0, future=future)
        deferred = independent_reference(config, fixed_plan(36,1), 0, future=future)
        self.assertEqual(maintained['records'][0]['work_orders'][0]['started_at'],1)
        self.assertEqual(maintained['delay_hours'],1.5)
        self.assertEqual(deferred['delay_hours'],1)
        self.assertEqual(maintained['terminal_maintenance_hours'],0)
        self.assertEqual(deferred['terminal_maintenance_hours'],48)

    def test_congestion_leaves_maintenance_and_adds_corrective_work(self):
        config = settings()['D319']
        low = evaluate_plans(config, [fixed_plan(36, 0), fixed_plan(36, 1)], list(range(20)))
        self.assertGreater(low['terminal_maintenance_hours'][0].mean(),0)
        self.assertGreater(low['corrective_jobs'][1].mean(),low['corrective_jobs'][0].mean())
        np.testing.assert_allclose(low['maintenance_completed_hours']+low['terminal_maintenance_hours'],
                                   config.opening_maintenance_hours+4*config.due_hours)

    def test_common_future_and_no_future_peek_in_one_quarter_charges(self):
        config = settings()['D207']
        a, b = fixed_plan(36, .5), fixed_plan(60, 0)
        b['quarters'][0] = dict(a['quarters'][0])
        values = evaluate_plans(config, [a,b], [104])
        np.testing.assert_allclose(values['quarter_maintenance_hours'][0,0,0], values['quarter_maintenance_hours'][1,0,0])
        np.testing.assert_allclose(values['quarter_accrued_delay_hours'][0,0,0], values['quarter_accrued_delay_hours'][1,0,0])
        self.assertEqual(draw_future(config,104),draw_future(config,104))
        self.assertNotEqual(draw_future(config,104),draw_future(config,105))

    def test_resource_and_load_dials_with_independent_pools(self):
        multi = replace(settings()['D207'], technician_pools=2, ordinary_jobs_per_quarter=4,
                        repair_cv=.4, corrective_rate_per_deferred_hour=.2)
        plan = fixed_plan()
        actual = evaluate_plans(multi,[plan],[123])
        one = replace(multi, technician_pools=1)
        left = evaluate_plan(one,plan,123)
        right = evaluate_plan(one,plan,100000123)
        ref = independent_reference(multi,plan,123)
        for key in ('cost','delay_hours','terminal_maintenance_hours','terminal_repair_hours'):
            self.assertAlmostEqual(actual[key][0,0],left[key]+right[key],places=7)
            self.assertAlmostEqual(actual[key][0,0],ref[key],places=7)

    def test_feasible_grid_and_unauthorized_decisions(self):
        self.assertEqual(len(enumerate_plans()),6561)
        self.assertEqual(len(enumerate_plans([36,48], [0])),16)
        self.assertEqual(len(enumerate_plans([36,48], [0,.5])),256)
        for bad in ({}, {'quarters':[]}, {'quarters':[{'technician_hours':True,'deferral_fraction':0}]*4},
                    {'quarters':[{'technician_hours':72,'deferral_fraction':0}]*4},
                    {'quarters':[{'technician_hours':48.0,'deferral_fraction':0}]*4}):
            with self.assertRaises(ValueError):
                validate_plan(bad)
        with self.assertRaises(ValueError):
            enumerate_plans([72],[0])


if __name__=='__main__':
    unittest.main()
