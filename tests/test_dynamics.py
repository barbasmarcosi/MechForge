import importlib.util
import json
import math
import unittest
from pathlib import Path
from mechforge.fourbar import Design

@unittest.skipUnless(importlib.util.find_spec('numpy'), 'optional dynamics dependency unavailable')
class DynamicsTests(unittest.TestCase):
    def test_velocity_acceleration(self):
        import numpy as np
        from mechforge.dynamics import kinematics
        d=Design(100,25,110,55); omega=4.; h=1e-4
        for theta in (0.,0.8,2.1,4.5):
            for (p,q,v,a,_,_),(pl,ql,*_),(pr,qr,*__) in zip(kinematics(d,theta,omega),kinematics(d,theta-h,omega),kinematics(d,theta+h,omega)):
                center=(p+q)/2; left=(pl+ql)/2; right=(pr+qr)/2
                np.testing.assert_allclose(v,(right-left)*omega/(2*h),atol=1e-8)
                np.testing.assert_allclose(a,(right+left-2*center)*omega**2/h**2,atol=2e-6)
    def test_power_and_refinement(self):
        from mechforge.dynamics import simulate
        spec=json.loads((Path(__file__).parents[1]/'examples/dynamics.json').read_text())
        a=simulate(spec)['summary']; b=simulate({**spec,'samples':720})['summary']
        self.assertLess(a['max_power_balance_error_w'],1e-10)
        self.assertLess(a['max_finite_difference_power_error_w'],1e-7)
        self.assertLess(a['max_force_moment_residual_mixed_si'],1e-10)
        self.assertGreater(a['peak_abs_input_torque_nm'],0)
        self.assertLess(abs(a['peak_abs_input_torque_nm']-b['peak_abs_input_torque_nm']),1e-4)
    def test_invalid_mass(self):
        from mechforge.dynamics import simulate
        spec=json.loads((Path(__file__).parents[1]/'examples/dynamics.json').read_text())
        with self.assertRaises(ValueError): simulate({**spec,'masses_kg':[0,1,1]})
