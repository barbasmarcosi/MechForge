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
