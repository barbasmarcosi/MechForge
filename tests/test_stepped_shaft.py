"""Nominal insertion and piecewise shaft calculations."""
import json
import math
from pathlib import Path
import unittest

from mechforge.stepped_shaft import _entry, _source, _stack
from mechforge.stepped_shaft_screen import screen

ROOT = Path(__file__).parents[1]
SPEC = json.loads((ROOT / 'examples/stepped-shaft.json').read_bytes())['spec']


class SteppedShaft(unittest.TestCase):
    def test_nominal_gear_open_side_and_blocked_fit_envelope(self):
        row, _, _ = _source(SPEC)
        items = {b['id'].removeprefix('driven_'): b for b in row['bom'] if b['id'].startswith('driven_')}
        design = {**SPEC, 'spacer_od_mm': 6.4}
        tol = SPEC['geometry_tolerance_mm']
        zones, stations = _stack(items, design, 'upper')
        self.assertTrue(_entry(zones, stations['gear'], 5., 'lower', tol)['passable'])
        self.assertEqual(_entry(zones, stations['gear'], 5., 'upper', tol)['blocking_zones'], ['gear_shoulder'])
        envelope = [(name, lo, hi, 5.009 if name.endswith('journal') else d) for name, lo, hi, d in zones]
        self.assertEqual(_entry(envelope, stations['gear'], 5., 'lower', tol)['blocking_zones'], ['lower_journal'])
        zones, stations = _stack(items, design, 'both')
        self.assertFalse(any(_entry(zones, stations['gear'], 5., side, tol)['passable']
                             for side in ('lower', 'upper')))

    def test_piecewise_screen_recovers_uniform_analytic_deflection_and_stress(self):
        request = {'span_m': .1, 'young_pa': 200e9,
                   'radial_loads': [{'x_m': .05, 'force_n': [6., 8.]}],
                   'torques': [{'x_m': 0., 'torque_nm': .1}, {'x_m': .05, 'torque_nm': -.1}]}
        zones = [('uniform', -2., 102., 5.)]
        result = screen(zones, (0., 100.), request)
        diameter = .005
        inertia = math.pi * diameter**4/64
        deflection = 10.*.1**3/(48*request['young_pa']*inertia)
        stress = math.hypot(32*.25/(math.pi*diameter**3), math.sqrt(3)*16*.1/(math.pi*diameter**3))
        self.assertAlmostEqual(result['peak_deflection_m'], deflection, places=12)
        self.assertAlmostEqual(result['peak_deflection_station_m'], .05, places=12)
        self.assertAlmostEqual(result['peak_nominal_stress']['von_mises_pa'], stress, places=5)
        stepped = screen([('left', -2., 30., 4.9), ('middle', 30., 65., 5.),
                          ('right', 65., 102., 4.9)], (0., 100.), request)
        self.assertGreater(stepped['peak_deflection_m'], deflection)
        self.assertLess(stepped['peak_deflection_m'], deflection*(5/4.9)**4)
