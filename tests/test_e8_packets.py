"""No paid calls. Attack export boundaries, temporal split and inquiry accounting."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from studies.build_evidence_e8.packet import (
    generate_packet,builder_bundle,verify_packet,validate_public,EvidenceBroker,encoded)

class PacketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)/'packet'
        generate_packet(cls.root,building=6,heldout=3)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_conditions(self):
        for c in 'ABCD':
            b=builder_bundle(self.root,c)
            self.assertEqual('building_logs.json' in b,c in 'BCD')
            self.assertEqual('procedures.md' in b,c in 'ACD')
            self.assertTrue(validate_public(b))
    def test_temporal_holdout(self):
        building=builder_bundle(self.root,'B')['building_logs.json']
        held=json.loads((self.root/'evaluator_only/heldout.json').read_text())
        self.assertLess(max(x['date'] for x in building),min(x['date'] for x in held))
        public=encoded(builder_bundle(self.root,'D'))
        self.assertNotIn(held[0]['operation'],public)
        self.assertNotIn('heldout_truth',public)
    def test_rejections_and_outcomes_observed(self):
        ops=builder_bundle(self.root,'B')['building_logs.json'];rows=[r for o in ops for r in o['history']]
        self.assertTrue(any(r.get('status')=='rejected' for r in rows))
        self.assertTrue(any(r.get('result')=='fail' for r in rows))
        self.assertTrue(any(r.get('result')=='pass' for r in rows))
        self.assertTrue(any(r.get('activity')=='repair' for r in rows))
    def test_no_internal_keys_and_source(self):
        text=encoded(builder_bundle(self.root,'D'))
        for token in ('"phase"','"end"','"inspections"','failure_probability','outcomes_EVALUATOR_ONLY','expected_output','studies.workshop','/workspace/'):
            self.assertNotIn(token,text)
    def test_canary_fields_rejected(self):
        for target in ('record','context','job','resource'):
            with self.subTest(target=target):
                b=deepcopy(builder_bundle(self.root,'C'))
                item={'record':b['building_logs.json'][0]['history'][0], 'context':b['building_logs.json'][0]['context'],
                      'job':b['job_sheets.json'][0], 'resource':b['resources.json']}[target]
                item['unexpected_rule_hint']='canary'
                with self.assertRaises(ValueError):validate_public(b)
        for k in ('phase','end','inspections','failure_probability','optimal_action','expected_output','source_code'):
            b=deepcopy(builder_bundle(self.root,'C'));b['building_logs.json'][0]['history'][0][k]='canary'
            with self.assertRaises(ValueError):validate_public(b)
    def test_comments_and_paths_rejected(self):
        b=deepcopy(builder_bundle(self.root,'A'));b['interface.py.txt']+='\n# Hidden rule: something\n'
        with self.assertRaises(ValueError):validate_public(b)
        b=deepcopy(builder_bundle(self.root,'A'));b['procedures.md']+='\nThe true failure rate is 0.3.'
        with self.assertRaises(ValueError):validate_public(b)
        b=deepcopy(builder_bundle(self.root,'A'));b['../../evaluator.json']={}
        with self.assertRaises(ValueError):validate_public(b)
    def test_hash_mutation_and_extra_file(self):
        import shutil
        with tempfile.TemporaryDirectory() as t:
            q=Path(t)/'p';shutil.copytree(self.root,q)
            p=q/'C/public/procedures.md';p.write_text(p.read_text()+'edited')
            with self.assertRaises(ValueError):builder_bundle(q,'C')
        with tempfile.TemporaryDirectory() as t:
            q=Path(t)/'p';shutil.copytree(self.root,q);(q/'D/public/extra.txt').write_text('secret')
            with self.assertRaises(ValueError):builder_bundle(q,'D')
    def test_private_metadata_noninterference(self):
        # Holding operational evidence fixed, private parameters/targets cannot
        # influence what the serializer exports. Re-sealing is evaluator-only.
        import shutil
        with tempfile.TemporaryDirectory() as t:
            q=Path(t)/'p';shutil.copytree(self.root,q)
            p=q/'evaluator_only/design.json';d=json.loads(p.read_text());d['failure_probability']=.999;p.write_text(encoded(d))
            held=q/'evaluator_only/heldout_truth.json';held.write_text(encoded({'canary':'secret target'}))
            freeze=json.loads((q/'freeze.json').read_text())
            for f in (p,held):freeze['files'][str(f.relative_to(q))]=sha256(f.read_bytes()).hexdigest()
            (q/'freeze.json').write_text(encoded(freeze))
            for c in 'ABCD':self.assertEqual(builder_bundle(self.root,c),builder_bundle(q,c))
    def test_inquiry_budgets(self):
        for c in 'ABC':
            b=EvidenceBroker(self.root,c)
            self.assertEqual(b.ask('who performs setup and inspection'),{'status':'unavailable'})
            self.assertEqual(b.cost,0)
        b=EvidenceBroker(self.root,'D')
        for _ in range(4):self.assertEqual(b.ask('unknown question')['answer'],"I don't know.")
        self.assertEqual(b.ask('who performs setup and inspection'),{'status':'unavailable'})
        self.assertEqual(b.trial({'commands':[{'at':0,'verb':'start','machine':'bad','job':'A'}],'until':2})['charge'],5)
        rejected=b.trial({'source_code':'private'})
        self.assertEqual(rejected,{'status':'rejected','message':'request not accepted','charge':5})
        self.assertEqual(b.trial({'commands':[],'until':1}),{'status':'unavailable'})
        self.assertEqual(b.cost,14)
        self.assertEqual((b.q,b.t),(4,2))
    def test_question_paraphrases(self):
        a=EvidenceBroker(self.root,'D');b=EvidenceBroker(self.root,'D')
        pairs=[('who performs setup and inspection','Which technician handles preparation and checking?'),
               ('can a machine be reassigned after processing','Can the machine take another job when processing finishes?'),
               ('what happens after a failed inspection','What should happen when the quality check fails?'),
               ('how often does inspection fail','What is the probability of inspection failure?')]
        for first,second in pairs:self.assertEqual(a.ask(first)['answer'],b.ask(second)['answer'])
        self.assertEqual(a.cost,4)

    def test_answers_never_give_true_rate(self):
        b=EvidenceBroker(self.root,'D')
        self.assertEqual(b.ask('how often does inspection fail')['answer'],"I don't know.")
        self.assertEqual(b.ask('can a second inspection fail')['answer'],"I don't know.")
        self.assertTrue(b.ask('who performs setup and inspection')['answer'].startswith('The same'))

if __name__=='__main__':unittest.main()
