import json
import math
from pathlib import Path
import unittest

from mechforge.functional_clearance import search


def specification(name):
    examples = Path(__file__).resolve().parents[1] / 'examples'
    return json.loads((examples / f'{name}.json').read_bytes())['spec']


class FunctionalClearance(unittest.TestCase):
    def test_plane_and_tilted_plate(self):
        result = search(specification('clearance-guide-envelope'))
        operating, adverse = result['load_cases']
        exact = 60e-6 - 10e-6 - .005 * math.sin(.001) - 9e-6
        self.assertLessEqual(operating['lower_bound_m'], exact)
        self.assertAlmostEqual(operating['lower_bound_m'], exact, places=11)
        self.assertEqual(operating['status'], 'verified_bound')
        self.assertEqual(adverse['status'], 'unresolved')
        self.assertEqual(result['summary']['status'], 'unresolved')

    def test_distance_bound_uses_relative_motion(self):
        spec = specification('clearance-guide-envelope')
        spec['separating_normal'] = None
        case = spec['load_cases'][0]
        case['features'][1]['translation_m'][0] = .00304
        check = search(spec)['load_cases'][0]
        self.assertAlmostEqual(check['translation_contribution_m'], -math.hypot(40e-6, 10e-6))

    def test_gear_reference_does_not_assume_missing_deformation(self):
        result = search(specification('clearance-gear-under-load'))
        check, = result['load_cases']
        self.assertEqual(result['summary']['status'], 'insufficient_data')
        self.assertIsNone(check['lower_bound_m'])
        self.assertIn('driver_gear.translation_m', check['missing'])
        self.assertIn('driven_gear.rotation_rad', check['missing'])
