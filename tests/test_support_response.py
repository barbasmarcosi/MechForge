from copy import deepcopy
import math
import unittest

from mechforge.support_response import _one, validate_config


class SupportResponse(unittest.TestCase):
    def setUp(self):
        self.model = {
            'stiffness_lower_n_m': [100000., 200000.], 'force_upper_n': [2., 2.],
            'stiffness_source': 'test stiffness', 'force_source': 'test whole-travel envelope',
            'tolerance_m': {'moving_m': 2e-6, 'fixed_m': 3e-6, 'relative_uncertainty_m': 1e-6,
                            'fixed_mount_motion_m': 2e-6},
            'max_center_shift_m': .0001, 'max_tilt_rad': .01, 'max_elastic_travel_m': 25e-6,
            'min_unloaded_gap_m': 10e-6,
        }
        self.support = {
            'body': 'shaft', 'nominal_radial_gap_lower_bound_m': 24.99e-6, 'cad_distances_m': [25e-6, 25e-6],
            'readback_allowance_m': 1e-8, 'sleeve_centers_z_m': [-.01, .01],
            'sleeves': [{'id': 'left'}, {'id': 'right'}],
            'reactions': [{'samples': [{'forces_on_sleeves_n': [[.6, .8, 0.], [0., 1., 0.]]}]}],
        }

    def test_two_stations_preserve_force_norm_and_include_clearance_takeup(self):
        validate_config({'shaft': self.model})
        result = _one(self.support, self.model, 'analytic', linear=False)
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(result['observed_peak_force_n'], [1., 1.])
        self.assertAlmostEqual(result['elastic_travel_upper_m'][0], 20e-6)
        self.assertAlmostEqual(result['station_motion_upper_m'][1], 43.01e-6)
        self.assertAlmostEqual(result['center_shift_upper_m'], 48.01e-6)
        self.assertAlmostEqual(result['tilt_upper_rad'], math.asin(96.02e-6/.02))
        self.assertAlmostEqual(result['unloaded_fit']['load_cases'][0]['lower_bound_m'], 18.99e-6)

    def test_underspecified_envelope_and_weak_response_are_distinct(self):
        model = deepcopy(self.model)
        model['force_upper_n'] = [.5, .5]
        result = _one(self.support, model, 'analytic', linear=False)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('supplied_load_caps', result['failures'])
        model['force_upper_n'] = [2., 2.]
        model['stiffness_lower_n_m'] = [10000., 10000.]
        result = _one(self.support, model, 'analytic', linear=False)
        self.assertEqual(result['status'], 'verification_pending')
        self.assertIn('elastic_travel', result['failures'])
