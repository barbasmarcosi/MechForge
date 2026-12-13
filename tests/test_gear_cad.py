"""E018 gear_cad: CQ Gears solids measured independently (cad profile, optional)."""
import os
import unittest

from mechforge import backends, gear_cad, gear_examples

HAVE_CQ_GEARS = backends.probe().get('cq_gears', {}).get('status') == 'available'


def spec(**kw):
    s = dict(gear_examples.request(0.1099)['spec'])
    s.update(kw)
    return s


class Validation(unittest.TestCase):
    def test_rejects_bore_through_root(self):
        with self.assertRaises(ValueError):
            gear_cad.search(spec(bore_m=8e-3))

    def test_missing_profile_is_reported(self):
        old = os.environ.get('MECHFORGE_PYTHON_CAD')
        os.environ['MECHFORGE_PYTHON_CAD'] = '/nonexistent/python'
        try:
            r = gear_cad.search(spec())
        finally:
            if old is None: os.environ.pop('MECHFORGE_PYTHON_CAD')
            else: os.environ['MECHFORGE_PYTHON_CAD'] = old
        self.assertEqual(r['summary']['status'], 'backend_unavailable')


@unittest.skipUnless(HAVE_CQ_GEARS, 'cad profile with cq_gears not installed')
class WithCQGears(unittest.TestCase):
    def test_backlash_pair_passes_independent_checks(self):
        r = gear_cad.search(spec(mesh_samples=2))
        self.assertEqual(r['summary']['status'], 'checks_passed', r['summary'])
        self.assertAlmostEqual(r['derived']['nominal_contact_ratio'], 1.6111, places=3)
        for s in r['mesh']['sweeps']:
            self.assertEqual(s['common_volume_max_mm3'], 0.0)


if __name__ == '__main__':
    unittest.main()
