import json
from pathlib import Path
import tempfile
import unittest

from mechforge.audit_evidence import audit
from mechforge.run import digest


class EvidenceAuditTests(unittest.TestCase):
    def test_nested_artifacts_hash_exact_bytes_on_both_platforms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertFalse(audit(root)['valid'])
            run = root / 'experiment' / 'run'
            (run / 'cad').mkdir(parents=True)
            files = {'request.json': b'{}\n', 'result.json': b'{}\n', 'cad/a.step': b'a\n'}
            for name, data in files.items():
                (run / name).write_bytes(data)
            hashes = {name: digest(data) for name, data in files.items()}
            manifest = run / 'manifest.json'
            manifest.write_text(json.dumps({'artifacts_sha256': hashes}))
            self.assertTrue(audit(root)['valid'])
            hashes['cad\\a.step'] = hashes.pop('cad/a.step')
            manifest.write_text(json.dumps({'artifacts_sha256': hashes}))
            self.assertTrue(audit(root)['valid'])
            (run / 'cad/a.step').write_bytes(b'a\r\n')
            (run / 'result.json').unlink()
            (run / 'extra').touch()
            report = audit(root)
            self.assertFalse(report['valid'])
            self.assertEqual(report['failures']['experiment/run'], {
                'valid': False, 'missing': ['result.json'], 'modified': ['cad/a.step'],
                'unexpected': ['extra']})

    def test_malformed_manifests_do_not_abort_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in [('a', '{'), ('b', '{"artifacts_sha256": {}}')]:
                (root / name).mkdir()
                (root / name / 'manifest.json').write_text(data)
            report = audit(root)
            self.assertEqual(set(report['failures']), {'a', 'b'})
            self.assertEqual(report['verified'], 0)
