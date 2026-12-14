"""E061: the rocker (four-bar) family in the IR and the grammar."""
import json
from pathlib import Path
import unittest

from mechforge import ir, synthesis

ROOT = Path(__file__).parents[1]
SPEC = json.loads((ROOT / 'examples/synthesis-rocker.json').read_text())


class RockerIR(unittest.TestCase):
    def test_compile_measure_and_closed_form_agree(self):
        designs = synthesis.topologies(SPEC['requirement'], SPEC['grammar'])
        direct = next(d for d in designs if len(d['components']) ==
                      4)  # motor, crank, rod, rocker: the direct-drive four-bar
        graph, outputs = ir.compile_design(direct, SPEC['material'])
        self.assertEqual(outputs[0]['kind'], 'rocker')
        self.assertAlmostEqual(outputs[0]['rocker_len_m'], 0.07, places=12)
        case = {'id': 'requirement', 'rpm': 60.0,
                'loads': [{'body': 'a', 'wrench_com': [2.0, 0.0, 0.0]}]}
        rep = ir.measure(graph, outputs, case, 72)
        self.assertEqual(rep['outputs']['a']['cycles_per_motor_rev'], 1)
        from mechforge.planar import Mechanism
        sim = Mechanism({**graph, 'loads': case['loads']}).simulate(60.0, 72)
        v = ir.verify(graph, outputs, case, sim['rows'])
        self.assertLess(v['max_pose_error'], SPEC['verify_tolerances']['pose'])
        self.assertLess(v['max_torque_error_nm'], SPEC['verify_tolerances']['torque_nm'])
        # The closed-form sweep matches the independent fourbar module's sampled estimate.
        self.assertAlmostEqual(v['outputs']['a']['stroke_rad'], 0.5897, delta=1e-3)
        self.assertTrue(0.5 <= v['outputs']['a']['stroke_rad'] <= 0.7)

    def test_invalid_rockers_fail_closed(self):
        bad = json.loads(json.dumps(SPEC))
        bad['requirement']['outputs'][0]['branch'] = 0
        with self.assertRaises(ValueError):
            synthesis.build(bad, None)
        bad = json.loads(json.dumps(SPEC))
        bad['requirement']['outputs'][0]['pivot_options_m'] = [[0.02, 0.0]]  # pivot on the crank pin
        result = synthesis.build(bad, None)
        self.assertEqual(result['summary']['verified'], 0)
        self.assertTrue(all(r['failures'] for r in result['candidates']))


class RockerGrammar(unittest.TestCase):
    def test_four_bar_architecture_verified_on_the_development_case(self):
        result = synthesis.build(SPEC, None)
        self.assertEqual(result['summary']['topologies'], 3)  # (), (-2), (-3) for one output
        self.assertEqual(result['summary']['verified'], 1)
        self.assertEqual(result['verified'][0]['chains'], [[]])  # direct drive: 1 cycle per motor rev
        self.assertEqual(result['winner']['verification']['failures'], [])
        committed = json.loads((ROOT / 'evidence/e061-synthesis-rocker/result.json').read_text())
        self.assertEqual(committed['summary']['verified'], 1)
        self.assertEqual(committed['verified'][0]['chains'], [[]])


if __name__ == '__main__':
    unittest.main()
