"""Test that load-transfer balance agrees with dynamics and detects wrong reactions."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from mechforge.planar import Mechanism
from mechforge.planar_loads import transfer
from mechforge.synthesis import search

ROOT = Path(__file__).parents[1]


class PlanarLoads(unittest.TestCase):
    def test_actions_balance_for_all_joint_types_and_corrupted_sample_fails(self):
        request = json.loads((ROOT / 'examples/requirements-to-machine-typed.json').read_bytes())['spec']
        result = search({'schema_version': 1, **request['design']})
        winner = result['winner']
        graph = {**winner['mechanism'], 'loads': winner['case']['loads']}
        reference = Mechanism(graph).simulate(winner['case']['rpm'], winner['samples'])
        report = transfer(graph, reference['rows'], request['load_balance'])
        self.assertEqual(report['status'], 'verified')
        self.assertEqual(len(report['samples']), winner['samples'] + 1)
        for key, residual in report['max_balance_residual'].items():
            self.assertLess(residual, request['load_balance'][key])

        bad = deepcopy(reference['rows'][0])
        bad['constraint_multipliers'][-1] += .1
        report = transfer(graph, [bad], request['load_balance'])
        self.assertEqual(report['status'], 'failed')
        self.assertEqual(report['failed_metrics'], ['moment_nm'])
        self.assertAlmostEqual(report['max_balance_residual']['moment_nm'], .1)
