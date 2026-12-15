import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch

from mechforge import synthesis
from mechforge.machine import _rotary_supports
from mechforge.rotary_support import spindle_properties


class RotarySupport(unittest.TestCase):
    def test_synthesis_mass_includes_both_journals(self):
        path = Path(__file__).resolve().parents[1] / 'examples/machine-spindle-slider.json'
        design = json.loads(path.read_bytes())['spec']['design']
        winner = synthesis.build({'schema_version': 1, **design}, None, max_finalists=1)['winner']
        motor = next(body for body in winner['mechanism']['bodies'] if body['id'] == 'motor')
        radius = .004
        added_mass = math.pi * radius**2 * .024 * 2700
        disk_mass = math.pi * .02**2 * .004 * 2700
        self.assertAlmostEqual(motor['mass_kg'], disk_mass+added_mass)
        self.assertAlmostEqual(motor['inertia_kg_m2'], (disk_mass*.02**2+added_mass*radius**2)/2)

    def test_indistinct_shoulder_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'below'):
            spindle_properties(.01, .004, {'journal_radius_m': .01, 'journal_length_m': .02}, 2700)

    def test_required_support_waits_for_verified_loads(self):
        with patch('mechforge.rotary_support.analyze') as supports:
            stage = _rotary_supports(Path('.'), {}, {}, {'status': 'failed'})
            self.assertEqual(stage['status'], 'verification_pending')
            supports.assert_not_called()
