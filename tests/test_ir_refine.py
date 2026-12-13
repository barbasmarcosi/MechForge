import json
from pathlib import Path
import unittest

from mechforge.ir_refine import pressure_check, search


class RefinementTests(unittest.TestCase):
    def setUp(self):
        grid = json.loads((Path(__file__).parents[1]/'examples/ir-pin.json').read_bytes())['spec']
        grid['options']['radius_m'] = [.015]
        grid['samples_per_output_cycle'] = 72
        self.spec = dict(schema_version=1, grid=grid, max_evaluations=4)

    def test_stop_before_optimization(self):
        self.spec['grid']['requirement']['peak_torque_nm_max'] = .01
        result = search(self.spec)
        self.assertEqual(result['summary']['status'], 'no_candidate')
        self.assertEqual(result['trials'], [])
        self.assertIsNone(result['winner'])

    def test_bounded_refinement(self):
        result = search(self.spec)
        self.assertLessEqual(result['optimizer']['evaluations'], 4)
        self.assertTrue(result['pressure_check']['passed'])
        self.assertLessEqual(len(result['trials']), 4)
        self.assertEqual(result['summary']['status'], 'candidate_found')
        winner = result['winner']
        self.assertEqual(winner['samples'], 144)
        self.assertEqual(winner['verification']['failures'], [])
        self.assertLess(winner['choice'][0]['rod_m'], .08)
        self.assertEqual(self.spec['grid']['options']['rod_m'], [.03, .08])

    def test_bad_budget(self):
        self.spec['max_evaluations'] = True
        with self.assertRaises(ValueError):
            search(self.spec)

    def test_e047_between_sample_violation(self):
        folder = Path(__file__).parents[1]/'evidence/e047-refine/nominal'
        row = json.loads((folder/'result.json').read_bytes())['winner']
        grid = self.spec['grid']
        self.assertTrue(pressure_check(grid, row, 240, polish=False)['passed'])
        self.assertFalse(pressure_check(grid, row, 240, polish=True)['passed'])
