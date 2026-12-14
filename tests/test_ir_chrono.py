import json
from pathlib import Path
import unittest

from mechforge.chrono_dynamics import _reaction_error
from mechforge.ir_chrono import comparison, compare_pin_forces
from mechforge.run import verify


ROOT = Path(__file__).parents[1]/'evidence'


class TransferTests(unittest.TestCase):
    def test_mixed_output_reactions(self):
        folder = ROOT/'e052-mixed'
        results = compare_pin_forces(folder/'exact', folder/'chrono')
        self.assertEqual(set(results), {'a', 'b'})
        for result in results.values():
            self.assertEqual(result['samples'], 240)
            self.assertTrue(result['passed'])

    def test_archived_transfers(self):
        for source, name in [('e046-pin/240', 'grid'), ('e048-pressure/redesign', 'redesign')]:
            folder = ROOT/'e051-ir-chrono'/name
            self.assertTrue(verify(folder)['valid'])
            request = json.loads((folder/'request.json').read_bytes())
            self.assertEqual(comparison(ROOT/source), request)
            result = json.loads((folder/'result.json').read_bytes())
            self.assertEqual(result['summary']['status'], 'comparison_passed')
            joints = request['spec']['mechanism']['joints']
            required = {i for i, j in enumerate(joints) if j['kind'] == 'revolute'}
            for row in result['chrono_rows'][1:]:
                indices = [rec['joint_index'] for rec in row['reactions'] if rec['joint_index'] in required]
                self.assertCountEqual(indices, required)

    def test_reject_unverified_source(self):
        with self.assertRaisesRegex(ValueError, 'verified winner'):
            comparison(ROOT/'e047-refine/infeasible')

    def test_incomplete_reactions_cannot_pass(self):
        good = dict(joint_index=0, force_on_b_n=[2., 1.])
        for records in ([], [good, good], [dict(good, force_on_b_n=[float('nan'), 1.])]):
            with self.assertRaises(ValueError):
                _reaction_error([dict(kind='revolute')], [0], records, [2., 1.])

    def test_transverse_reaction_uses_the_rotating_a_frame(self):
        import math
        joints = [{'kind': 'point_on_line', 'axis_a': [1., 0.], 'a': 'slot'}]
        record = {'joint_index': 0, 'force_on_b_n': [-3., 0.]}
        self.assertAlmostEqual(_reaction_error(joints, [0], [record], [3.], {'slot': math.pi / 2}), 0.)
        with self.assertRaisesRegex(ValueError, 'Missing joint reactions'):
            _reaction_error(joints, [0], [], [3.], {'slot': math.pi / 2})
