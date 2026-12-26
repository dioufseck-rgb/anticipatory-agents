import unittest
from collections import Counter
from studies.depot1.design import probe_assignments, main_assignments, score_outcome


class DesignTests(unittest.TestCase):
    def test_probe_phases_balanced_and_reproducible(self):
        rows = probe_assignments(['D101','D207','D319'])
        self.assertEqual(rows, probe_assignments(['D101','D207','D319']))
        self.assertEqual(len(rows), 15)
        self.assertTrue(all(r['phase']=='pricing' and r['repeat']==0 for r in rows[:3]))
        self.assertEqual(Counter(r['packet_id'] for r in rows), {'D101':5,'D207':5,'D319':5})
        self.assertEqual({r['arm'] for r in rows}, {'reasoning_only'})

    def test_main_every_arm_every_packet(self):
        rows = main_assignments(['fresh1','fresh2'])
        self.assertEqual(len(rows), 6)
        for p in ('fresh1','fresh2'):
            self.assertEqual({r['arm'] for r in rows if r['packet_id']==p},
                             {'reasoning_only','control','constitution'})

    def test_duplicate_ids_refused(self):
        with self.assertRaises(ValueError): probe_assignments(['a','a'])
        with self.assertRaises(ValueError): main_assignments(['a','a'])

    def test_failure_uses_current_plan_without_becoming_success(self):
        plan = {'quarters':[{'technician_hours':36,'deferral_fraction':0.0} for _ in range(4)]}
        packet = {'authority':{'quarters':4,'technician_hours_options':[36,48,60],
                               'deferral_fraction_options':[0,.5,1]},'current_plan':plan}
        result = score_outcome(packet, None, 'invalid_final', lambda p: {'cost':0})
        self.assertFalse(result['valid_decision'])
        self.assertTrue(result['fallback_used'])
        self.assertEqual(result['executed_plan'], plan)
        self.assertEqual(result['evaluation']['cost'], 0)
        self.assertEqual(result['failure'], 'invalid_final')
        accepted = score_outcome(packet, {'plan':plan}, 'completed', lambda p: {'cost':0})
        self.assertTrue(accepted['valid_decision'])
        self.assertFalse(accepted['fallback_used'])
        invalid = {'plan':{'quarters':[{'technician_hours':999,'deferral_fraction':0}]*4}}
        rejected = score_outcome(packet, invalid, 'completed', lambda p: {'cost':0})
        self.assertFalse(rejected['valid_decision'])
        self.assertEqual(rejected['executed_plan'], plan)


if __name__ == '__main__':
    unittest.main()
