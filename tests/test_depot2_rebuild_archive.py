"""Evidence transport checks: restoration is exact and conflicts never overwrite."""
from pathlib import Path
import gzip
import tempfile
import unittest
from studies.depot2_rebuild.archive import pack,unpack


class ArchiveTests(unittest.TestCase):
    def fixture(self,root):
        (root/'development-001').mkdir()
        (root/'evaluation-001').mkdir()
        with gzip.open(root/'development-001/example.jsonl.gz','wt') as f:
            f.write('{"cost": 42}\n')
        (root/'development-001/setting-00.json').write_text('{"setting": 0}\n')
        (root/'evaluation-001/no_change-56000-fixed.json').write_text('{"complete": true}\n')

    def test_exact_restore_including_detail(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root);manifest=pack(root,limit=100)
            expected={r['path']:(root/r['path']).read_bytes() for r in manifest['files']}
            self.assertEqual(len(expected),3)
            for name in expected:(root/name).unlink()
            self.assertEqual(unpack(root)['files'],3)
            for name,data in expected.items():self.assertEqual((root/name).read_bytes(),data)
            self.assertEqual(unpack(root,True)['files'],3)

    def test_large_summary_restored(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root)
            summary=root/'evaluation-001/summary.json'
            data='{\"payload\":\"'+'x'*250000+'\"}\n'
            summary.write_text(data);manifest=pack(root)
            self.assertIn('evaluation-001/summary.json',[x['path'] for x in manifest['files']])
            summary.unlink();unpack(root)
            self.assertEqual(summary.read_text(),data)

    def test_local_conflict_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root);pack(root)
            changed=root/'development-001/setting-00.json';changed.write_text('changed')
            with self.assertRaisesRegex(ValueError,'refusing overwrite'):unpack(root)
            self.assertEqual(changed.read_text(),'changed')

    def test_tampered_chunk_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root);manifest=pack(root)
            chunk=root/'trace_archives'/manifest['chunks'][0]['name']
            chunk.write_bytes(chunk.read_bytes()+b'corruption')
            with self.assertRaisesRegex(ValueError,'Archive hash mismatch'):unpack(root)


if __name__=='__main__':unittest.main()
