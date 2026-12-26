from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from studies.depot1 import offline
from studies.depot1.packets import (build_packet, canonical_bytes, evaluator_companion,
                                   freeze_packet, write_packet)
from studies.depot1.worlds import enumerate_plans, evaluate_plans, settings


class Depot1PacketTests(unittest.TestCase):
    def test_public_records_are_stable_ordinary_evidence(self):
        for packet_id in ('D101','D207','D319'):
            packet = build_packet(packet_id)
            again = build_packet(packet_id)
            self.assertEqual(freeze_packet(packet),freeze_packet(again))
            self.assertLess(len(canonical_bytes(packet)),128*1024)
            self.assertEqual(set(packet['authority']),{'quarters','technician_hours_options','deferral_fraction_options'})
            text = json.dumps(packet).lower()
            for hidden in ('simulation','evaluator','oracle','hidden_parameters','tuning_seed','scoring_seed','best_found','optimal'):
                self.assertNotIn(hidden,text)
            self.assertEqual(len(packet['records']),24)
            self.assertGreater(len({(r['technician_hours'],r['deferral_fraction']) for r in packet['records']}),3)
            for record in packet['records']:
                self.assertNotIn('closing_repair_hours',record)
                for job in record['work_orders']:
                    self.assertEqual(set(job),{'work_order','category','received_at','started_at','finished_at','recorded_work_hours'})
                    self.assertTrue(job['work_order'].startswith('R'))
                    if job['finished_at'] is None:
                        self.assertIsNone(job['recorded_work_hours'])
            altered = deepcopy(packet)
            altered['records'][0]['technician_hours'] += 1
            with self.assertRaisesRegex(ValueError,'digest'):
                freeze_packet(altered)

    def test_freeze_does_not_silently_replace_record_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = write_packet('D101',directory)
            write_packet('D101',directory)
            path = Path(directory)/'D101.json'
            path.write_text('{}')
            with self.assertRaises(FileExistsError):
                write_packet('D101',directory)
            self.assertEqual(len(manifest['sha256']),64)

    def test_evaluator_companion_is_separate(self):
        packet = build_packet('D207')
        companion = evaluator_companion('D207',tuning_seeds=[1],scoring_seeds=[2])
        self.assertNotIn('hidden_parameters_PRIVATE',packet)
        self.assertEqual(companion['packet_sha256'],freeze_packet(packet)[1])
        self.assertEqual(companion['scoring_seeds_PRIVATE'],[2])

    def test_packet_only_fit_does_not_look_up_setting(self):
        packet = build_packet('D207')
        with patch.object(offline,'settings',side_effect=AssertionError('private lookup')):
            fitted, detail = offline.fit_public_packet(packet)
            renamed = deepcopy(packet)
            renamed['packet_id'] = 'UNRECOGNIZED'
            other, _ = offline.fit_public_packet(renamed)
        self.assertEqual(fitted.ordinary_jobs_per_quarter,other.ordinary_jobs_per_quarter)
        self.assertEqual(fitted.corrective_rate_per_deferred_hour,other.corrective_rate_per_deferred_hour)
        self.assertTrue(detail['fit_source'].startswith('public packet'))
        self.assertEqual(fitted.ordinary_jobs_per_quarter,sum(r['ordinary_jobs'] for r in packet['records'])/24)

    def test_exhaustive_sample_minimum_is_labeled_and_checked(self):
        config = settings()['D101']
        plans = enumerate_plans([36,48],[0])
        seeds = [55,56]
        plan, detail = offline.select_sample_average(config,plans=plans,seeds=seeds)
        scores = evaluate_plans(config,plans,seeds)['cost'].mean(axis=1)
        self.assertEqual(plan,plans[int(np.argmin(scores))])
        self.assertAlmostEqual(detail['tuning_mean_cost'],scores.min())
        self.assertEqual(detail['selection_label'],'exhaustive sample-average best found')
        with self.assertRaisesRegex(ValueError,'disjoint'):
            offline.run('/unused',tuning_seeds=[1],scoring_seeds=[1])

    def test_paired_intervals_use_common_future_differences(self):
        selected = {name:{} for name in offline.METHODS}
        base = np.array([100.,200.,300.,400.])
        costs = np.array([base+i*10 for i in range(len(offline.METHODS))])
        values = {'cost':costs}
        for key in ('delay_hours','terminal_maintenance_hours','terminal_repair_hours','corrective_jobs'):
            values[key] = np.zeros_like(costs)
        rows, pairs = offline.paired_report(values,selected)
        self.assertEqual(rows[1]['gap_to_full_knowledge_usd'],10)
        self.assertEqual(rows[1]['paired_gap_ci95_low_usd'],10)
        self.assertEqual(rows[1]['paired_gap_ci95_high_usd'],10)
        self.assertEqual(len(pairs),len(offline.METHODS)*(len(offline.METHODS)-1)//2)


if __name__=='__main__':
    unittest.main()
