"""E024 complementary_checks: helpers in the core, the tools in the optional optimization profile."""
import copy
import itertools
import math
import unittest

import numpy as np

from mechforge import backends, complementary, complementary_examples

HAVE = backends.probe().get('optimization', {}).get('status') == 'available'


class Helpers(unittest.TestCase):
    def test_front_and_hypervolume(self):
        pts = [(0, 3), (1, 1), (2, 2), (3, 0), (1, 1.5)]
        self.assertEqual(sorted(complementary._front(pts)), [0, 1, 3])
        # Union of three rectangles to the reference point (4, 4): 4*1 + 3*2 + 1*1 = 11.
        self.assertAlmostEqual(complementary._hv2d([pts[i] for i in (0, 1, 3)], (4, 4)), 11.)

    def test_product_sobol_against_quadrature(self):
        bounds, powers = [(1., 2.), (.5, 1.5), (2., 3.)], [1, 3, -4]
        S1, ST = complementary._product_sobol(bounds, powers)
        n = 200  # midpoint quadrature on a full grid, independent of the closed form
        axes = [a + (b - a) * (np.arange(n) + .5) / n for a, b in bounds]
        g = [x ** p for x, p in zip(axes, powers)]
        Y = np.einsum('i,j,k->ijk', *g); V = Y.var()
        for i in range(3):
            others = tuple(k for k in range(3) if k != i)
            self.assertAlmostEqual(S1[i], Y.mean(axis=others).var() / V, places=4)
            self.assertAlmostEqual(ST[i], Y.var(axis=i).mean() / V, places=4)

    def test_rejects_oversized_grid(self):
        spec = copy.deepcopy(complementary_examples.request()['spec'])
        spec['grid']['driven_teeth'] = list(range(9, 200))
        with self.assertRaises(ValueError):
            complementary.search(spec)


@unittest.skipUnless(HAVE, 'optimization profile not installed')
class WithProfile(unittest.TestCase):
    def test_all_checks_pass(self):
        spec = complementary_examples.request()['spec']
        spec['pymoo']['seeds'] = [1]; spec['salib']['n'] = 1024; spec['salib']['ishigami_n'] = 8192
        r = complementary.search(spec)
        self.assertEqual(r['summary']['failed_checks'], [])
        self.assertEqual(r['pymoo']['space_size'], 4160)
        self.assertLess(abs(r['openmdao']['d_opt_m'] - r['openmdao']['closed_form']['d_m']), 1e-9)


if __name__ == '__main__':
    unittest.main()
