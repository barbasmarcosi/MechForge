import json
from pathlib import Path
import unittest

from mechforge.ir_refine import search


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
