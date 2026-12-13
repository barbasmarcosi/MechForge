"""E019 fem_solid: STEP -> Gmsh -> CalculiX (cad + structural profiles, optional)."""
import os
import tempfile
import unittest
from pathlib import Path

from mechforge import backends, fem_examples, fem_solid

PROBE = backends.probe()
HAVE = PROBE.get('gmsh_calculix', {}).get('status') == 'available' and PROBE.get('cq_gears', {}).get('status') == 'available'


class References(unittest.TestCase):
    def test_closed_forms(self):
        spec = fem_examples.request()['spec']
        torsion = next(c for c in spec['cases'] if c['id'] == 'shaft_torsion')
        r = fem_solid.references(torsion, spec['material'])
        self.assertAlmostEqual(r['midspan_surface_shear_pa'], 16 * 10 / (3.141592653589793 * .01 ** 3), delta=1)

    def test_point_load_closed_forms(self):
        mat = {'young_pa': 200e9, 'poisson': .3}
        case = {'section': 'circle', 'length_m': .03, 'diameter_m': .005, 'analysis': 'simply_supported_point_load',
                'force_n': 100., 'load_x_m': .015, 'measure_x_m': .0075}
        r = fem_solid.references(case, mat)
        I = 3.141592653589793 * .005 ** 4 / 64
        self.assertAlmostEqual(r['load_point_deflection_euler_bernoulli_m'], -100 * .03 ** 3 / (48 * 200e9 * I), delta=1e-15)
        # at the load the measure-section formula must give the same value
        self.assertAlmostEqual(fem_solid.references(dict(case, measure_x_m=.015), mat)['measure_deflection_m'],
                               r['load_point_deflection_m'], delta=1e-15)
        self.assertEqual(r['support_reaction_n'], [50., 50.])

    def test_point_load_positions_validated(self):
        spec = fem_examples.request()['spec']
        spec['cases'] = [{'id': 'x', 'section': 'circle', 'length_m': .03, 'diameter_m': .005, 'analysis': 'simply_supported_point_load',
                          'force_n': 1., 'load_x_m': .01, 'measure_x_m': .02}]
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            fem_solid.search(spec, Path(tmp))


@unittest.skipUnless(HAVE, 'cad and structural profiles not installed')
class WithCalculix(unittest.TestCase):
    def test_torsion_coarse(self):
        spec = fem_examples.request()['spec']
        spec['cases'] = [c for c in spec['cases'] if c['id'] == 'shaft_torsion']
        spec['mesh_divisions'] = [2, 3]
        with tempfile.TemporaryDirectory() as tmp:
            r = fem_solid.search(spec, Path(tmp))
        # two coarse meshes are not expected to meet the convergence gate; accuracy gates must hold
        errors = [c for c in r['checks'] if c['check'].endswith(':error_rel')]
        self.assertTrue(errors and all(c['passed'] for c in errors), r['checks'])


if __name__ == '__main__':
    unittest.main()
