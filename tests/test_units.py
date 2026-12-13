import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from mechforge import units

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = {
    'fem_solid': ROOT / 'evidence/e019-gmsh-calculix/run',
    'gear_cad': ROOT / 'evidence/e018-cq-gears/runs/e015_pair_designed_backlash',
    'components': ROOT / 'evidence/e018-cq-warehouse/e015_hardware',
    'rotor_modal': ROOT / 'evidence/e020-ross/runs/jeffcott_rotor',
}


class SuffixTests(unittest.TestCase):
    def test_suffix_grammar(self):
        self.assertEqual(units.key_unit('length_m'), 'm')
        self.assertEqual(units.key_unit('thickness_mm_max'), 'mm')
        self.assertEqual(units.key_unit('torque_nm'), 'N*m')
        self.assertEqual(units.key_unit('omega_rad_s'), 'rad/s')
        self.assertEqual(units.key_unit('polar_inertia_kg_m2'), 'kg*m**2')
        self.assertEqual(units.key_unit('stiffness_n_m'), 'N/m')
        self.assertIsNone(units.key_unit('teeth'))
        self.assertIsNone(units.key_unit('m'))

    def test_unavailable_reported(self):
        saved = units.UREG
        try:
            units.UREG = None
            self.assertEqual(units.check_run(EVIDENCE['gear_cad'])['status'], 'unavailable')
        finally:
            units.UREG = saved


@unittest.skipUnless(units.available(), 'pint not installed in this interpreter')
class PintTests(unittest.TestCase):
    def test_name_and_unit_disagree(self):
        a = units.audit_keys({'torque_n': 1.0, 'midspan_bending_stress_m': 2.0, 'mass_kg': 3.0, 'tip_twist_rad': 0.1})
        bad = sorted(m['key'] for m in a['mismatches'])
        self.assertEqual(bad, ['midspan_bending_stress_m', 'torque_n'])
        self.assertEqual(a['unit_keys'], 4)

    def test_committed_evidence_passes(self):
        for task, run in EVIDENCE.items():
            r = units.check_run(run)
            self.assertEqual(r['task'], task)
            self.assertEqual(r['status'], 'checks_passed', (task, r['failed_checks']))
            self.assertGreater(len(r['boundary_checks']), 0)

    def _mutated(self, task, mutate):
        tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp)
        for f in ('request.json', 'result.json'):
            shutil.copy(EVIDENCE[task] / f, tmp / f)
        res = json.loads((tmp / 'result.json').read_text()); mutate(res)
        (tmp / 'result.json').write_text(json.dumps(res))
        return units.check_run(tmp)

    def test_step_left_in_mm_is_caught(self):
        def mm_mesh(res):  # as if Gmsh had not scaled the millimetre STEP to metres
            for case in res['cases']:
                for lv in case['levels']:
                    lv['mesh']['bbox_m'] = [[1e3 * v for v in p] for p in lv['mesh']['bbox_m']]
        r = self._mutated('fem_solid', mm_mesh)
        self.assertEqual(r['status'], 'checks_failed')
        self.assertTrue(all('mesh_' in c for c in r['failed_checks']))
        self.assertEqual(len(r['failed_checks']), 5 * 3 * 3)  # 5 cases x 3 meshes x (length, y, z)

    def test_wrong_reference_formula_is_caught(self):
        def bad_ref(res):
            res['cases'][0]['reference']['tip_deflection_m'] *= 1e-3
        r = self._mutated('fem_solid', bad_ref)
        self.assertEqual(r['failed_checks'], ['bar_cantilever:ref_tip_deflection'])

    def test_gear_radius_in_metres_is_caught(self):
        def m_radius(res):
            for g in res['gears']:
                g['geometry']['bbox_xy_halfwidth_mm'] *= 1e-3
        r = self._mutated('gear_cad', m_radius)
        self.assertEqual(sorted(r['failed_checks']), ['driven:tip_radius_step_mm_vs_module', 'driver:tip_radius_step_mm_vs_module'])

    def test_component_dimension_in_mm_is_caught(self):
        def mm_dims(res):
            res['components'][0]['dimensions']['bore_d_m'] = 5.0
        r = self._mutated('components', mm_dims)
        self.assertEqual(r['failed_checks'], ['bearing_625:bore_d_m_vs_table_mm'])

    def test_rotor_mass_mismatch_is_caught(self):
        def heavy(res):
            res['ross']['rotor_mass_kg'] *= 1000
        r = self._mutated('rotor_modal', heavy)
        self.assertEqual(r['failed_checks'], ['rotor_mass_vs_geometry'])


if __name__ == '__main__':
    unittest.main()
