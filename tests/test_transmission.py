"""E028 transmission pipeline: the parts that need no optional profile."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from mechforge import transmission, units

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence' / 'e028-transmission' / 'run'


class Pipeline(unittest.TestCase):
    def test_rejects_output_outside_repository(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            transmission.pipeline(transmission.requirements(), Path(d) / 'out')

    def test_infeasible_requirements_stop_after_stage(self):
        req = transmission.requirements(); req['gear']['max_center_distance_m'] = .002
        out = ROOT / 'tests' / '_tmp_transmission'
        shutil.rmtree(out, ignore_errors=True)
        try:
            summary = transmission.pipeline(req, out)
            self.assertEqual([s['step'] for s in summary['steps']], ['1_stage'])
            self.assertTrue(summary['notes'] and 'No stage candidate' in summary['notes'][0])
            self.assertEqual(json.loads((out / 'bom.json').read_text()), [])
            self.assertIn('No stage candidate', (out / 'report.md').read_text())
        finally:
            shutil.rmtree(out, ignore_errors=True)


@unittest.skipUnless(units.available() and (EVIDENCE / '4_rotor' / 'result.json').is_file(), 'pint or E028 evidence missing')
class LumpedDiskAudit(unittest.TestCase):
    def test_rotor_run_with_lumped_disk_passes_unit_audit(self):
        a = units.check_run(EVIDENCE / '4_rotor')
        self.assertEqual(a['status'], 'checks_passed', a['failed_checks'])
        names = {c['check'] for c in a['boundary_checks']}
        self.assertTrue({'disk0:mass_vs_request', 'disk0:Id_vs_request', 'disk0:Ip_vs_request', 'rotor_mass_vs_geometry'} <= names)

    def test_changed_disk_inertia_is_caught(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            shutil.copy(EVIDENCE / '4_rotor' / 'request.json', d)
            res = json.loads((EVIDENCE / '4_rotor' / 'result.json').read_text())
            res['ross']['disk_Ip_kg_m2'][0] *= 1e6  # inertia passed in g*mm^2 by mistake
            (d / 'result.json').write_text(json.dumps(res))
            self.assertIn('disk0:Ip_vs_request', units.check_run(d)['failed_checks'])


if __name__ == '__main__':
    unittest.main()
