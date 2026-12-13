import copy
import math
import unittest

from mechforge.ir import check, compile_design, measure, verify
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
