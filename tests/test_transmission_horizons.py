import json
from pathlib import Path
import unittest

from mechforge import ir, synthesis
from mechforge.speed_ratio import window


EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def specification(name):
    return {'schema_version': 1, **json.loads((EXAMPLES / f'{name}.json').read_bytes())['spec']['design']}


class TransmissionContracts(unittest.TestCase):
    def test_rational_branches_share_six_motor_turns(self):
        result = synthesis.build(specification('machine-rational-branches'), None, max_finalists=1)
        winner = result['winner']
        self.assertEqual(winner['horizon'], {'motor_revolutions': 6, 'periodic': True})
        self.assertEqual(winner['samples'], 648)
        self.assertAlmostEqual(winner['metrics']['outputs']['shaft']['speed_rpm'], 90)
        self.assertAlmostEqual(winner['metrics']['outputs']['a']['strokes_per_min'], 20)
        self.assertIn(['frequency'], [row['failures'] for row in result['candidates']])

    def test_rational_period_accounts_for_intermediate_shafts(self):
        spec = specification('machine-rational-branches')
        spec['requirement']['outputs'] = spec['requirement']['outputs'][:1]
        design = synthesis.assemble(spec['requirement'], [[{'numerator': -1, 'denominator': 3}, -3]],
                                    spec['grammar'])
        graph, outputs = ir.compile_design(design, spec['material'])
        self.assertEqual(outputs[0]['cycles_per_motor_rev'], 1)
        self.assertEqual(window(graph, 60, 72), ({'motor_revolutions': 3, 'periodic': True}, 216))

    def test_real_ratio_requires_declared_duration(self):
        spec = specification('machine-real-ratio')
        result = synthesis.build(spec, None, max_finalists=1)
        winner = result['winner']
        self.assertEqual(winner['horizon'], {'motor_revolutions': 1.25, 'periodic': False})
        self.assertAlmostEqual(winner['metrics']['outputs']['shaft']['speed_rpm'],
                               spec['requirement']['outputs'][0]['speed_rpm'])
        del spec['requirement']['simulation_duration_s']
        result = synthesis.build(spec, None, max_finalists=1)
        self.assertIsNone(result['winner'])
        self.assertIn(['insufficient_data'], [row['failures'] for row in result['candidates']])
