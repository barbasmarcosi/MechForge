"""E022 collision_sweep: certified rotation sweep with python-fcl (cad profile optional)."""
import copy
import tempfile
import unittest
from pathlib import Path

from mechforge import backends, collision, collision_examples

HAVE = backends.probe().get('fcl', {}).get('status') == 'available'


class Validation(unittest.TestCase):
    def test_rejects_bad_specs(self):
        base = collision_examples.request()['spec']
        for change in ({'floor_m': 0.}, {'ccd_steps': 1000}, {'gear_runs': ['/etc']},
                       {'tessellation': {'linear_m': 1e-3, 'angular_rad': 0.05}}):
            spec = {**copy.deepcopy(base), **change}
            with self.assertRaises(ValueError):
                collision.search(spec, Path(tempfile.mkdtemp()))

    def test_needs_run_folder(self):
        with self.assertRaises(ValueError):
            collision.search(collision_examples.request()['spec'])


@unittest.skipUnless(HAVE, 'cad profile with python-fcl not installed')
class WithFcl(unittest.TestCase):
    def test_method_checks_pass(self):
        with tempfile.TemporaryDirectory() as d:
            r = collision.search(collision_examples.request()['spec'], Path(d))
        self.assertEqual(r['summary']['method_failed_checks'], [])
        byid = {p['id']: p for p in r['pairs']}
        self.assertEqual(byid['orbit_validation']['sweep']['status'], 'below_floor')
        self.assertEqual(byid['e015_pair_designed_backlash:nominal']['sweep']['status'], 'clear')
        self.assertEqual(byid['e015_pair_designed_backlash:center_minus_60um']['sweep']['status'], 'contact')
        self.assertEqual(byid['e015_pair_zero_backlash:nominal']['sweep']['status'], 'contact')
        # FCL's own CCD lands on the analytic contact; its gear-pair results are recorded, not asserted
        self.assertTrue(next(c for c in r['checks'] if c['check'] == 'orbit_validation:fcl_ccd_exact_distance_at_contact_m')['passed'])


if __name__ == '__main__':
    unittest.main()
