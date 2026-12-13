import math
import unittest

import numpy as np

from mechforge.assembly import attach
from mechforge.assembly_examples import request
from mechforge.compiler import compile_chain
from mechforge.drivetrain import gear_pair
from mechforge.load_feedback import mesh_force, search, steady_loads


class LoadFeedbackTest(unittest.TestCase):
    def setUp(self):
        self.spec = request(); base = self.spec['compiler']
        initial, _, _ = compile_chain(self.spec['radius_m'], self.spec['rod_m'], [-2], base['geometry'])
        self.pair = gear_pair(-2, 18, .0005)
        self.graph, _ = attach(initial, self.pair, .005, self.spec['geometry'])  # annulus masses are enough here

    def test_mesh_force_moments(self):
        lam = .3; f = mesh_force(lam, self.pair); rb, ra = self.pair['pitch_radius_m'][1], self.pair['pitch_radius_m'][0]
        self.assertAlmostEqual(-rb * f[1], lam, places=12)                  # moment about the driven centre
        self.assertAlmostEqual(ra * -f[1], 2 * lam, places=12)              # moment of the reaction about the driver centre
        self.assertGreater(f[0], 0)                                         # separating: driven gear pushed away from the driver
        self.assertAlmostEqual(f[0], abs(f[1]) * math.tan(math.radians(20)), places=12)
        self.assertGreater(mesh_force(-lam, self.pair)[0], 0)

    def test_rebuilt_loads_balance(self):
        cases = self.spec['compiler']['cases']
        out = steady_loads(self.graph, self.pair, cases, 2 * self.spec['compiler']['samples'] * 2)
        for case in out:
            self.assertLess(case['equilibrium_residual'], 1e-12)
            peak = max(np.linalg.norm(r['driven']['load_n']) for r in case['rows'])
            mesh = max(r['driven']['mesh_force_n'] for r in case['rows'])
            self.assertGreater(peak, mesh)  # the crank shaft carries more than the mesh force alone

    def test_cad_properties_required(self):
        with self.assertRaises(ValueError):
            search({**self.spec, 'max_equilibrium_residual': 1e-9})


if __name__ == '__main__':
    unittest.main()
