import copy
import math
import json
from pathlib import Path
import unittest

from mechforge.ir import check, compile_design, measure, verify, search
from mechforge.ir_examples import MATERIAL
from mechforge.planar import Mechanism


def branch():
    return {'components': [{'id': 'm', 'kind': 'motor', 'params': {'position_m': [0, 0]}},
                           {'id': 'g', 'kind': 'gear_stage', 'params': {'ratio': -3, 'position_m': [0, -.03]}},
                           {'id': 'c1', 'kind': 'crank', 'params': {'radius_m': .015, 'phase_rad': .3}},
                           {'id': 'r1', 'kind': 'rod', 'params': {'length_m': .05}},
                           {'id': 's1', 'kind': 'slider', 'params': {'axis_rad': math.pi}},
                           {'id': 'c2', 'kind': 'crank', 'params': {'radius_m': .01, 'phase_rad': 0.}},
                           {'id': 'r2', 'kind': 'rod', 'params': {'length_m': .05}},
                           {'id': 's2', 'kind': 'slider', 'params': {'axis_rad': 0.}}],
            'connections': [{'from': ['m', 'shaft'], 'to': ['g', 'in']}, {'from': ['g', 'out'], 'to': ['c1', 'shaft']},
                            {'from': ['c1', 'pin'], 'to': ['r1', 'a']}, {'from': ['r1', 'b'], 'to': ['s1', 'pin']},
                            {'from': ['m', 'shaft'], 'to': ['c2', 'shaft']}, {'from': ['c2', 'pin'], 'to': ['r2', 'a']},
                            {'from': ['r2', 'b'], 'to': ['s2', 'pin']}]}


class IRTest(unittest.TestCase):
    def pin_spec(self):
        return json.loads((Path(__file__).parents[1] / 'examples/ir-pin.json').read_bytes())['spec']

    def test_pin_contract(self):
        spec = self.pin_spec()
        spec['schema_version'] = 1
        with self.assertRaisesRegex(ValueError, 'schema 2'):
            search(spec)
        spec['schema_version'] = 2
        spec['requirement']['outputs'][0]['max_speed_m_s'] = 0.
        with self.assertRaisesRegex(ValueError, 'Expected exactly'):
            search(spec)
        del spec['requirement']['outputs'][0]['max_speed_m_s']
        spec['requirement']['outputs'][0]['pin_diameter_m'] = spec['material']['link_width_m']
        with self.assertRaisesRegex(ValueError, 'ligament'):
            search(spec)

    def test_oblique_yoke_negative_ratio_and_slot_end(self):
        spec = json.loads((Path(__file__).parents[1]/'examples/ir-mixed.json').read_bytes())['spec']
        spec['requirement']['outputs'] = spec['requirement']['outputs'][1:]
        spec['options']['rod_m'] = [.05, .08]
        result = search(spec)
        self.assertEqual(result['summary']['evaluated'], 2)
        self.assertEqual(result['summary']['verified'], 1)
        self.assertIn('pin sweep', result['candidates'][1]['error'])
        row = result['winner']
        self.assertAlmostEqual(row['verification']['outputs']['b']['peak_speed_m_s'], .04*math.pi)
        graph, _ = compile_design(row['design'], spec['material'])
        mass = next(b['mass_kg'] for b in graph['bodies'] if b['id'] == 'b')
        self.assertAlmostEqual(mass, 7850*.008*(.02*.032-.003*.025))
        m = row['metrics']['outputs']['b']
        self.assertAlmostEqual(m['bearing_pressure_pa'], m['peak_pin_force_n']/(.008*.003))
        self.assertLess(m['sampled_pin_force_n'], m['peak_pin_force_n'])
        del spec['options']['rod_m']
        spec['requirement']['outputs'][0]['bearing_pressure_pa_max'] = (
            (m['sampled_pin_force_n'] + m['peak_pin_force_n']) / (2*.008*.003))
        self.assertEqual(search(spec)['candidates'][0]['failures'], ['b:bearing_pressure'])

    def test_unsampled_dead_centres(self):
        spec = self.pin_spec()
        spec['options'].update(radius_m=[.015], rod_m=[.08])
        output = spec['requirement']['outputs'][0]
        output['axis_options_rad'] = [.1234567]
        output['stroke_m']['max'] = .0299999999999
        row = search(spec)['candidates'][0]
        self.assertEqual(row['failures'], ['a:stroke'])
        self.assertLess(row['metrics']['outputs']['a']['sampled_stroke_m'], .03)
        spec['prefilter_stroke'] = True
        filtered = search(spec)
        self.assertEqual(filtered['summary']['solved'], 0)
        self.assertEqual(filtered['candidates'][0]['failures'], row['failures'])
        output['stroke_m'] = {'min': .03, 'max': .03}
        self.assertEqual(search(spec)['summary']['verified'], 1)

    def test_rotated_loaded_branch(self):
        spec = self.pin_spec()
        spec['options'].update(radius_m=[.015], rod_m=[.08])
        spec['requirement'].update(peak_torque_nm_max=2.)
        spec['requirement']['outputs'][0].update(strokes_per_min=120., axis_options_rad=[.4],
                                                 load_n=-8., bearing_pressure_pa_max=2e6)
        result = search(spec)
        self.assertEqual(result['summary']['verified'], 1)
        row = result['winner']
        self.assertLess(row['verification']['outputs']['a']['max_pin_force_error_n'], 1e-7)
        spec['requirement']['outputs'][0]['bearing_pressure_pa_max'] = 1.
        result = search(spec)
        self.assertIsNone(result['winner'])
        self.assertEqual(result['candidates'][0]['failures'], ['a:bearing_pressure'])

    def test_branching_design_solves_and_verifies(self):
        g, outs = compile_design(branch(), MATERIAL)
        case = {'id': 'x', 'rpm': 40, 'loads': [{'body': 's1', 'wrench_com': [8, 0, 0]}, {'body': 's2', 'wrench_com': [-6, 0, .01]}]}
        rep = measure(g, outs, case, 720)
        self.assertEqual(rep['outputs']['s1']['strokes_per_min'], 120)
        self.assertEqual(rep['outputs']['s2']['strokes_per_min'], 40)
        rows = Mechanism({**g, 'loads': case['loads']}).simulate(40, 720)['rows']
        v = verify(g, outs, case, rows)
        self.assertLess(v['max_pose_error'], 1e-9)
        self.assertLess(v['max_torque_error_nm'], 1e-8)

    def test_type_errors(self):
        bad = []
        d = branch(); d['connections'][2] = {'from': ['g', 'out'], 'to': ['r1', 'a']}; bad.append(d)          # rotary -> pin
        d = branch(); d['connections'].append({'from': ['c2', 'pin'], 'to': ['r1', 'a']}); bad.append(d)    # two sources
        d = branch(); del d['connections'][3]; bad.append(d)                                                # unconnected input
        d = branch(); d['connections'][0] = {'from': ['m', 'shaft'], 'to': ['s1', 'pin']}; bad.append(d)    # rotary -> pin port
        d = branch(); d['components'][0]['kind'] = 'gear_stage'; bad.append(d)                              # no motor
        for design in bad:
            with self.assertRaises(ValueError):
                check(copy.deepcopy(design))


if __name__ == '__main__':
    unittest.main()
