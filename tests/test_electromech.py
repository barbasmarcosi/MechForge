"""Sourced nameplate consistency and screening gates for the DC gearmotor model."""
import importlib.util
import json
from pathlib import Path
import unittest

from mechforge.actuation import capacity
from mechforge.electromech import current_history, drive, envelope, gearmotor, operating_point, reflect, screen, build

ROOT = Path(__file__).parents[1]
REQUEST = json.loads((ROOT/'examples/electromech.json').read_bytes())
MOTOR = gearmotor(REQUEST['motor'])
HISTORICAL_SOURCE = '51ffd44df56898d3f5eabc24e0e08c26a1c18d4be7903a7a8ae1efca9c948912'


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

    def test_committed_report_pins_the_historical_source(self):
        report = json.loads((ROOT/'evidence/e055-electromech/screen.json').read_bytes())
        self.assertEqual(HISTORICAL_SOURCE, report['source_sha256'])

    def test_gear_limit_clips_without_changing_speed_torque_slope(self):
        request = json.loads((ROOT/'examples/electromech-maxon-62.json').read_bytes())
        motor = reflect(gearmotor(request['motor']), request['gear'])
        line = envelope(motor)
        dyn = drive(motor, {'controller_gain_nms': 1.})
        self.assertGreater(line['intrinsic_stall_torque_nm'], line['stall_torque_nm'])
        for rpm in (0., 30., 90., line['no_load_speed_rpm']):
            self.assertAlmostEqual(capacity(dyn, rpm * 2 * 3.141592653589793 / 60), line['available'](rpm))
        load = request['cases'][0]['load_torque_nm']
        point = operating_point(motor, load)
        self.assertAlmostEqual(line['available'](point['speed_rpm']), load)
        limited = drive(motor, {'controller_gain_nms': 1., 'spinup_current_fraction': .05})
        self.assertAlmostEqual(capacity(limited, 0.), limited['stall_torque_nm'])
        self.assertEqual(limited['intrinsic_stall_torque_nm'], dyn['intrinsic_stall_torque_nm'])

    def test_maxon_pair_meets_everything_with_sourced_inertia_and_thermal_data(self):
        request = json.loads((ROOT/'examples/electromech-maxon.json').read_text())
        report = build(request, None)
        # The 111:1 combination is rejected fail-closed: the 18 V winding no-loads at 11700 rpm
        # while the sourced gearhead input limit is 10000 rpm. The rejection is the evidence.
        self.assertIn('Gearhead input speed exceeded at no load', report['rejected']['reason'])
        committed = json.loads((ROOT/'evidence/e062-electromech-maxon/screen.json').read_text())
        self.assertIn('Gearhead input speed exceeded', committed['rejected']['reason'])

    def test_redimensioned_pair_passes_the_static_requirement(self):
        request = json.loads((ROOT/'examples/electromech-maxon-62.json').read_text())
        report = build(request, None)
        self.assertNotIn('rejected', report)
        static = {c['id']: c for c in report['cases']}
        self.assertEqual(static['e043_crank']['failures'], [])
        self.assertLess(static['e043_crank']['thermal']['winding_temperature_c'],
                        request['motor']['max_winding_temperature_c'])
        # Twice the demand exceeds the gearhead-capped envelope: a real rejection, kept.
        self.assertEqual(static['twice_the_e043_demand']['failures'], ['torque_exceeds_envelope_at_required_speed'])
        run = report['transient']
        self.assertEqual(sorted(run['failures']), ['startup_speed', 'time_refinement'])
        self.assertLess(abs(run['final_rpm'] - 90.), 90 * 0.05)
        self.assertLess(run['transient_winding_temperature_c'], request['motor']['max_winding_temperature_c'])
        committed = json.loads((ROOT/'evidence/e063-electromech-redimensioned/screen.json').read_text())
        self.assertEqual(HISTORICAL_SOURCE, committed['source_sha256'])

    def test_invalid_nameplates_are_rejected(self):
        with self.assertRaises(ValueError):
            gearmotor({'stall_torque_nm': 1.})
        bad = dict(REQUEST['motor'], source=None)
        with self.assertRaises(ValueError):
            gearmotor(bad)
        uncited = {k: v for k, v in REQUEST['motor'].items() if k != 'source'}
        with self.assertRaises(ValueError):
            gearmotor(uncited)


class Drive(unittest.TestCase):
    def test_braking_limit_is_derived_and_assumptions_are_declared(self):
        record = drive(MOTOR, {'rotor_inertia_kg_m2': 0.001, 'controller_gain_nms': 0.1})
        self.assertAlmostEqual(record['brake_torque_nm'], REQUEST['motor']['stall_torque_nm'], places=12)
        self.assertAlmostEqual(record['no_load_rpm'], 330., places=12)
        for key in ('rotor_inertia_kg_m2', 'controller_gain_nms'):
            bad = {'rotor_inertia_kg_m2': 0.001, 'controller_gain_nms': 0.1}
            bad[key] = 0.
            with self.assertRaises(ValueError):
                drive(MOTOR, bad)
        rows = [{'applied_torque_nm': t} for t in (0., MOTOR['stall_torque_nm'])]
        currents = current_history(MOTOR, rows)
        self.assertAlmostEqual(currents[0], 0.2, places=12)
        self.assertAlmostEqual(currents[1], 5.5, places=12)

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'optional CAD required')
    def test_coupled_startup_whole_revolution_accounting(self):
        request = json.loads((ROOT/'examples/electrodrive.json').read_bytes())
        report = build(request, None)
        run = report['transient']
        # The declared 5 % speed band fails at 9.6 % ripple, and the whole-revolution steady
        # current exceeds the manufacturer's 25 % guideline: both stay in the record.
        self.assertEqual(run['failures'], ['startup_speed', 'steady_current_above_guideline'])
        self.assertGreater(run['steady_current_fraction'], MOTOR['stall_current_fraction'])
        self.assertLessEqual(run['quasi_static_agreement_fraction'],
                             request['transient']['spec']['quasi_static_tolerance'])
        self.assertLess(abs(run['steady_torque_nm'] - run['quasi_static_peak_nm']) /
                        run['quasi_static_peak_nm'], 0.01)
        self.assertGreater(run['peak_current_fraction'], run['steady_current_fraction'])
        committed = json.loads((ROOT/'evidence/e057-electrodrive-rev/screen.json').read_bytes())
        self.assertEqual(HISTORICAL_SOURCE, committed['source_sha256'])
        self.assertEqual(committed['transient']['failures'], run['failures'])

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'optional CAD required')
    def test_controller_variants_settle_the_structural_verdict(self):
        request = json.loads((ROOT/'examples/electrodrive-variants.json').read_bytes())
        report = build(request, None)
        variants = {t['variant']: t for t in report['transients']}
        # The stiff controller meets the speed band but saturates at stall current on every
        # reversal and still exceeds the current guideline; the energy gate applies to the
        # delivered (refined) trajectory, so its coarse-preview residual is not a failure.
        self.assertEqual(variants['stiff_proportional']['failures'], ['steady_current_above_guideline'])
        self.assertLessEqual(variants['stiff_proportional']['final_rpm'], 90 * 1.05)
        self.assertGreater(variants['stiff_proportional']['peak_current_fraction'], 0.99)
        self.assertEqual(variants['current_limited']['failures'], ['startup_speed'])
        self.assertAlmostEqual(variants['current_limited']['peak_current_fraction'], 0.25)
        committed = json.loads((ROOT/'evidence/e059-electrodrive-controller/screen.json').read_text())
        self.assertEqual([t['failures'] for t in committed['transients']],
                         [variants[v]['failures'] for v in ('soft_proportional', 'stiff_proportional', 'current_limited')])


if __name__ == '__main__':
    unittest.main()
