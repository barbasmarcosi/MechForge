import math
import unittest

from mechforge.pin_strength import _joint_force, demands


class PinStrength(unittest.TestCase):
    def test_single_shear_round_section_and_projected_bearing(self):
        values = demands(2., .002, .01, (.003, .004))
        self.assertAlmostEqual(values['shear_pa'], 2/(math.pi*.002**2))
        self.assertAlmostEqual(values['bending_pa'], .02/(math.pi*.004**3/32))
        self.assertAlmostEqual(values['bearing_a_pa'], 166666.66666666666)
        self.assertAlmostEqual(values['bearing_b_pa'], 125000.)

    def test_uses_vector_magnitude_and_requires_paired_actions(self):
        row = {'source': 'joint:4', 'force_n': [3., 4.]}
        reverse = {**row, 'force_n': [-3., -4.]}
        sample = {'input_angle_rad': .3, 'bodies': {'a': {'actions': [row]}, 'b': {'actions': [reverse]}}}
        data = [{'source': 'test', 'samples': [sample]}]
        self.assertEqual(_joint_force(data, 4, ('a', 'b'), 1e-8)['force_n'], 5.)
        reverse['force_n'] = [-3., -3.]
        with self.assertRaisesRegex(ValueError, 'equilibrium'):
            _joint_force(data, 4, ('a', 'b'), 1e-8)
