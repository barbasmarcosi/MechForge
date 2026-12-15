from pathlib import Path
import unittest
from unittest.mock import patch

from mechforge.linear_guide import _rail_loads, validate_config
from mechforge.machine import _linear_guides


class LinearGuide(unittest.TestCase):
    def test_reaction_couple_loads_opposite_rails_in_rotated_frame(self):
        sample = {'input_angle_rad': 0., 'bodies': {'moving': {'actions': [
            {'source': 'joint:7', 'point_m': [2., 3.04], 'force_n': [0., 0.], 'couple_nm': .02},
        ]}}}
        case, = _rail_loads([{'source': 'test', 'samples': [sample]}], 7, 'moving',
                            [2., 3.], [0., 1.], (.03, .05), [-.01, .01], .02,
                            {'force_n': 1e-8, 'moment_nm': 1e-8})
        self.assertEqual(case['peak_normal_load_by_rail_n'], [1., 1.])
        front, rear = case['samples'][0]['rail_actions']
        self.assertEqual((front['rail'], front['normal_force_on_rail_n']), (1, 1.))
        self.assertEqual((rear['rail'], rear['normal_force_on_rail_n']), (0, -1.))
        self.assertAlmostEqual(front['position_guide_m'][0], .03)
        self.assertAlmostEqual(rear['position_guide_m'][0], .05)

    def test_config_requires_explicit_positive_dimensions(self):
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            validate_config([])

    def test_mandatory_check_waits_for_load_transfer(self):
        with patch('mechforge.linear_guide.analyze') as materialize:
            stage = _linear_guides(Path('.'), {}, {}, {'status': 'failed'})
        self.assertEqual(stage['status'], 'verification_pending')
        materialize.assert_not_called()
