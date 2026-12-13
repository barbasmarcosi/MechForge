"""E020 rotor_modal: ROSS vs native Euler-Bernoulli FE (structural profile optional)."""
import math
import unittest

from mechforge import backends, rotor_examples, rotor_modal

HAVE = backends.probe().get('ross', {}).get('status') == 'available'


class Native(unittest.TestCase):
    def test_native_fe_matches_closed_form(self):
        s = rotor_examples.SHAFT
        w = rotor_modal.native_eb_modes(s, [], rotor_examples.BEARINGS, 2)
        ref = (math.pi / s['length_m']) ** 2 * math.sqrt(s['young_pa'] * s['diameter_m'] ** 2 / 16 / s['density_kg_m3'])
        self.assertAlmostEqual(w[0] / ref, 1., delta=1e-4)


@unittest.skipUnless(HAVE, 'structural profile with ROSS not installed')
class WithRoss(unittest.TestCase):
    def test_plain_shaft(self):
        r = rotor_modal.search(rotor_examples.request('plain_shaft')['spec'])
        self.assertEqual(r['summary']['status'], 'checks_passed', r['summary'])


if __name__ == '__main__':
    unittest.main()
