"""Offline regression tests. No external commands other than Python."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import PROJECTS, ROOT, preflight, inspect_report
from build import digest, extract, order, save
from verify_stage import audit, sources

class Regression(unittest.TestCase):
    def test_inputs_and_coverage(self):
        for key,cfg in PROJECTS.items():
            with self.subTest(project=key):
                preflight(key)
                inspect_report(key,ROOT/'receipts'/key)

    def test_damaged_archive(self):
        cfg=dict(PROJECTS['R04'],archive_sha256='0'*64)
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError,'archive hash'):
                extract('R04',cfg,Path(temp))

    def test_bad_member_digest(self):
        cfg=copy.deepcopy(PROJECTS['R12'])
        cfg['files']['Audit.lean']='0'*64
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError,'member mismatch'):
                extract('R12',cfg,Path(temp))

    def test_changed_source_and_unlisted_source(self):
        cfg=PROJECTS['R04']
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            extract('R04',cfg,path)
            extra=path/'Unexpected.lean'
            extra.write_text('example : True := trivial\n')
            with self.assertRaisesRegex(ValueError,'extra Lean source'):
                sources(path,cfg)
            (path/'Audit.lean').write_bytes(b'')
            with self.assertRaisesRegex(ValueError,'source changed'):
                sources(path,cfg)

    def test_name_substitution(self):
        with self.assertRaisesRegex(ValueError,'missing audited names'):
            audit("'other' does not depend on any axioms",['target'])

    def test_forbidden_axiom(self):
        with self.assertRaisesRegex(ValueError,'axiom at'):
            audit("'target' depends on axioms: [propext, sorryAx]",['target'])

    def test_nested_import_order(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            (path/'B').mkdir()
            (path/'B/C.lean').write_text('')
            (path/'A.lean').write_text('import B.C\n')
            self.assertEqual([p.name for p in order(path)],['C.lean','A.lean'])

    def test_false_report(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/'R04'
            shutil.copytree(ROOT/'receipts/R04',folder)
            p=folder/'result.json'
            doc=json.loads(p.read_bytes())
            doc['declarations']=128
            save(p,doc)
            with self.assertRaisesRegex(ValueError,'declaration count'):
                inspect_report('R04',folder)

    def test_altered_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/'R04'
            shutil.copytree(ROOT/'receipts/R04',folder)
            (folder/'kernel.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'changed receipt'):
                inspect_report('R04',folder)

if __name__=='__main__':
    unittest.main(verbosity=2)
