"""Packet boundary regressions; these test genuine evaluation leakage risks."""
from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile
import unittest
from zipfile import ZipFile

from studies.depot_entry_d1.packet import generate, export, verify, validate_public, PUBLIC_FILES


class TestDepotPacket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/'packet'
        generate(cls.root)
        cls.bundle={p.name:json.loads(p.read_text()) if p.suffix=='.json' else p.read_text()
                    for p in (cls.root/'public').iterdir() if p.name!='manifest.json'}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_export_contains_only_operating_material(self):
        target=Path(self.tmp.name)/'public.zip'
        export(self.root,target)
        with ZipFile(target) as archive:
            self.assertEqual(set(archive.namelist()),PUBLIC_FILES)
            self.assertNotIn('evaluator_only',','.join(archive.namelist()))
        self.assertTrue(verify(self.root))

    def test_nested_evaluator_result_is_rejected(self):
        altered=deepcopy(self.bundle)
        altered['records.json']['current_overhaul']['extra']={'optimal_action':'inspect'}
        with self.assertRaises(ValueError): validate_public(altered)

    def test_private_path_is_rejected(self):
        altered=deepcopy(self.bundle)
        altered['authority.md'] += '\nRead /workspace/hidden_world.py'
        with self.assertRaises(ValueError): validate_public(altered)

    def test_question_cannot_be_replaced_with_method_prompt(self):
        altered=deepcopy(self.bundle)
        altered['questions.json'][1]['request']='Use simulation to choose.'
        with self.assertRaises(ValueError): validate_public(altered)

    def test_handover_has_no_hidden_snapshot_or_forward_clock(self):
        current=self.bundle['records.json']['current_overhaul']
        self.assertEqual(set(current),{'context','history','clock_reading'})
        self.assertTrue(current['history'])
        self.assertTrue(all(row['at']<=current['clock_reading'] for row in current['history']))
        content=json.dumps(current)
        for forbidden in ('phase_ends_at','failure_probability','legal_actions','snapshot_PRIVATE'):
            self.assertNotIn(forbidden,content)

    def test_hash_check_rejects_changed_and_added_bytes(self):
        p=self.root/'public'/'authority.md';original=p.read_bytes()
        try:
            p.write_bytes(original+b'changed')
            with self.assertRaises(ValueError): verify(self.root)
        finally: p.write_bytes(original)
        p=self.root/'public'/'answer.txt'
        try:
            p.write_text('target answer')
            with self.assertRaises(ValueError): verify(self.root)
        finally: p.unlink()


if __name__=='__main__': unittest.main()
