"""Sourced nameplate consistency and screening gates for the DC gearmotor model."""
import hashlib
import json
from pathlib import Path
import unittest

from mechforge.electromech import envelope, gearmotor, operating_point, screen

ROOT = Path(__file__).parents[1]
REQUEST = json.loads((ROOT/'examples/electromech.json').read_bytes())
MOTOR = gearmotor(REQUEST['motor'])


class NameplateModel(unittest.TestCase):
    def test_model_is_anchored_on_the_sourced_points(self):
        self.assertAlmostEqual(MOTOR['resistance_ohm'], 12 / 5.5)
        line = envelope(MOTOR)
        self.assertAlmostEqual(line['available'](0.), REQUEST['motor']['stall_torque_nm'], places=12)
        self.assertAlmostEqual(line['available'](330.), 0., places=12)
        # Current is torque-proportional above the no-load draw.
        point = operating_point(MOTOR, 0.)
        self.assertAlmostEqual(point['current_a'], 0.2, places=12)
        self.assertAlmostEqual(point['speed_rpm'], 330., places=12)
        # The line maximum T*omega/4 must match the source's stated maximum power.
        identity = line['stall_torque_nm'] * line['no_load_speed_rpm'] * 2 * 3.141592653589793 / 60 / 4
        self.assertLess(abs(identity - 12.) / 12., 0.05)

    def test_voltage_scales_the_line_and_keeps_the_identity(self):
        half = envelope(MOTOR, 6.)
        self.assertAlmostEqual(half['stall_current_a'], 2.75, places=12)
        self.assertAlmostEqual(half['stall_torque_nm'],
                               MOTOR['torque_per_ampere_nm'] * (2.75 - 0.2), places=12)
        self.assertAlmostEqual(half['no_load_speed_rpm'], 165., places=12)
        with self.assertRaises(ValueError):
            envelope(MOTOR, 0.)

    def test_screen_passes_the_stage_demand_and_rejects_the_doubled_load(self):
        passed, rejected = screen(MOTOR, REQUEST['cases'])
        load = REQUEST['cases'][0]['load_torque_nm']
        self.assertEqual(passed['id'], 'e028_driver_shaft')
        self.assertEqual(passed['failures'], [])
        expected_current = 0.2 + load / MOTOR['torque_per_ampere_nm']
        self.assertAlmostEqual(passed['current_a'], expected_current, places=12)
        self.assertAlmostEqual(passed['current_fraction_of_stall'], expected_current / 5.5, places=12)
        self.assertLessEqual(passed['current_fraction_of_stall'], MOTOR['stall_current_fraction'])
        self.assertAlmostEqual(passed['steady_speed_rpm'],
                               330 * (1 - load / REQUEST['motor']['stall_torque_nm']), places=12)
        self.assertEqual(rejected['id'], 'doubled_load')
        self.assertEqual(rejected['failures'], ['current_above_stall_fraction'])
        self.assertAlmostEqual(rejected['current_a'], 0.2 + 2 * load / MOTOR['torque_per_ampere_nm'], places=12)

    def test_committed_report_pins_the_current_source(self):
        report = json.loads((ROOT/'evidence/e055-electromech/screen.json').read_bytes())
        self.assertEqual(hashlib.sha256((ROOT/'mechforge/electromech.py').read_bytes()).hexdigest(),
                         report['source_sha256'])

    def test_invalid_nameplates_are_rejected(self):
        with self.assertRaises(ValueError):
            gearmotor({'stall_torque_nm': 1.})
        bad = dict(REQUEST['motor'], source=None)
        with self.assertRaises(ValueError):
            gearmotor(bad)
        uncited = {k: v for k, v in REQUEST['motor'].items() if k != 'source'}
        with self.assertRaises(ValueError):
            gearmotor(uncited)


if __name__ == '__main__':
    unittest.main()
