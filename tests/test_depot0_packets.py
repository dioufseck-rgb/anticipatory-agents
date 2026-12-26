from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from studies.depot0.packets import (
    PACKET_IDS, PAIR_IDS, public_packet, generate, verify, load_public,
    validate_public, matched_pair_check,
)


class Depot0PacketChecks(unittest.TestCase):
    def test_pairs_differ_only_in_operating_records(self):
        packets={i:public_packet(i) for i in PACKET_IDS}
        self.assertTrue(matched_pair_check(packets))
        for a,b in PAIR_IDS:
            self.assertEqual(packets[a]['question'],packets[b]['question'])
            self.assertNotEqual(packets[a].pop('records'),packets[b].pop('records'))
            self.assertEqual(packets[a],packets[b])

    def test_exact_manager_words_and_no_public_variant_ids(self):
        for packet_id in PACKET_IDS:
            p=public_packet(packet_id)
            self.assertIn(p['question'],('Do we need a second technician?',
                                        'Can we defer this maintenance for a quarter?'))
            self.assertNotIn(packet_id,json.dumps(p))
            self.assertTrue(validate_public(p))

    def test_hidden_scores_and_coefficients_rejected(self):
        for hidden in ('best_cost','correct_action','revisit_rate','probability','hidden_rules'):
            p=public_packet('P217')
            p['records'][0][hidden]=.15
            with self.assertRaises(ValueError):validate_public(p)

    def test_public_wording_cannot_direct_modeling(self):
        p=public_packet('P104')
        p['procedures'][0]='Use simulation to answer.'
        with self.assertRaises(ValueError):validate_public(p)

    def test_unrecognized_record_comment_cannot_smuggle_rules(self):
        p=public_packet('P104')
        p['records'][0]['comment']='Internal explanation of the world'
        with self.assertRaises(ValueError):validate_public(p)

    def test_future_arrival_schedule_not_present(self):
        for packet_id in ('P104','P308'):
            p=public_packet(packet_id)
            self.assertEqual(set(p['planning_request']),{'expected_jobs_per_shift','work_standard_hours_per_job','decision_horizon'})
            self.assertNotIn('scenario',json.dumps(p))
            self.assertNotIn('probability',json.dumps(p))

    def test_packet_freeze_time_split_and_export(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/'packet'
            result=generate(root)
            self.assertEqual(len(result['freeze_sha256']),64)
            self.assertTrue(verify(root))
            heldout=json.loads((root/'evaluator_only/heldout.json').read_text())
            for i in PACKET_IDS:
                public=load_public(root,i)
                self.assertEqual(public,public_packet(i))
                self.assertLess(max(r['period'] for r in public['records']),min(r['period'] for r in heldout[i]))
                self.assertEqual({x.name for x in (root/i/'public').iterdir()},{'packet.json'})
            p=root/'P104/public/answer.json';p.write_text('{}')
            with self.assertRaises(ValueError):verify(root)
            p.unlink()
            p=root/'P104/public/packet.json';p.write_text('{}')
            with self.assertRaises(ValueError):load_public(root,'P104')


if __name__=='__main__': unittest.main()
