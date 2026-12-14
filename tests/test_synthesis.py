"""E060 grammar tests: enumeration, typed validity, dedup, and the coverage increment."""
import json
from pathlib import Path
import unittest

from mechforge import ir, synthesis

ROOT = Path(__file__).parents[1]
SPEC = json.loads((ROOT / 'examples/synthesis.json').read_text())


class Grammar(unittest.TestCase):
    def test_enumeration_counts_and_dedup(self):
        seqs = synthesis.chains(2, (-2, -3))
        self.assertEqual(len(seqs), 7)  # (), two of length 1, four of length 2
        self.assertEqual(len(set(seqs)), 7)
        designs = synthesis.topologies(SPEC['requirement'], SPEC['grammar'])
        self.assertEqual(len(designs), 49)  # 7 chains per output, 2 outputs, distinct by construction
        keys = set()
        for design in designs:
            key = (tuple(sorted((c['id'], c['kind'], json.dumps(c['params'], sort_keys=True)) for c in design['components'])),
                   tuple(sorted((e['from'][0] + '.' + e['from'][1], e['to'][0] + '.' + e['to'][1])
                                for e in design['connections'])))
            self.assertNotIn(key, keys)
            keys.add(key)

    def test_every_generated_design_is_typed_valid(self):
        designs = synthesis.topologies(SPEC['requirement'], SPEC['grammar'])
        for design in designs:
            with self.subTest(components=len(design['components'])):
                ir.check(design)

    def test_prefix_sharing_builds_one_tree(self):
        designs = synthesis.topologies(SPEC['requirement'], SPEC['grammar'])
        # The architectures output a needs (-2,-3) or (-3,-2) and output b needs (-2):
        # exactly two, each with two stages, the first one shared.
        match = [d for d in designs
                 if sorted(tuple(c) for c in synthesis._chains_of(d, SPEC['requirement']))
                 in ([(-2,), (-2, -3)], [(-2,), (-3, -2)])]
        self.assertEqual(len(match), 2)
        stages = sorted(c['id'] for c in match[0]['components'] if c['kind'] == 'gear_stage')
        self.assertEqual(stages, ['stage_-2', 'stage_-2_-3'])
        connections = {(e['from'][0], e['to'][0]) for e in match[0]['connections']}
        self.assertIn(('motor', 'stage_-2'), connections)
        self.assertIn(('stage_-2', 'stage_-2_-3'), connections)
        self.assertIn(('stage_-2_-3', 'crank_b'), connections)
        self.assertIn(('stage_-2', 'crank_a'), connections)


class Coverage(unittest.TestCase):
    def test_rotary_endpoints_share_a_shaft_and_sum_signed_torques(self):
        req = {**SPEC['requirement'], 'outputs': [
            {'id': 'a', 'kind': 'rotary_output', 'speed_rpm': -120., 'load_torque_nm': .1},
            {'id': 'b', 'kind': 'rotary_output', 'speed_rpm': -120., 'load_torque_nm': .05},
        ], 'motor_rpm': 60., 'peak_torque_nm_max': .31}
        result = synthesis.build({**SPEC, 'requirement': req}, None)
        winner = result['winner']
        self.assertIsNotNone(winner)
        self.assertEqual(winner['chains'], [[-2], [-2]])
        self.assertAlmostEqual(winner['metrics']['peak_torque_nm'], .3)
        self.assertEqual(winner['verification']['outputs']['b']['speed_rpm'], -120.)
        self.assertLess(winner['verification']['max_torque_error_nm'], 1e-8)
        with self.assertRaisesRegex(ValueError, 'Candidate budget exceeded'):
            synthesis.build({**SPEC, 'requirement': req, 'max_candidates': 1}, None)

    def test_grammar_verifies_what_the_baseline_cannot_express(self):
        result = synthesis.build(SPEC, None)
        self.assertEqual(result['summary']['topologies'], 49)
        self.assertEqual(result['summary']['verified'], 2)
        chains = sorted(tuple(r['chains'][0]) for r in result['verified'])
        self.assertEqual(chains, [(-3, -2), (-2, -3)])
        winner = result['winner']
        self.assertEqual(winner['verification']['failures'], [])
        self.assertLessEqual(winner['metrics']['peak_torque_nm'], SPEC['requirement']['peak_torque_nm_max'])
        # Baseline over the same requirement: its per-path single stage cannot express ratio 6.
        base = {'schema_version': 1,
                'requirement': {'motor_rpm': SPEC['requirement']['motor_rpm'],
                                'outputs': [{k: o[k] for k in o if k != 'kind'}
                                            for o in SPEC['requirement']['outputs']],
                                'peak_torque_nm_max': SPEC['requirement']['peak_torque_nm_max']},
                'material': SPEC['material'],
                'options': {'stage_ratios': SPEC['grammar']['stage_ratios'], 'radius_m': [0.02, 0.03],
                            'rod_m': [0.08, 0.1], 'stage_spacing_m': SPEC['grammar']['stage_spacing_m']},
                'samples_per_output_cycle': SPEC['samples_per_output_cycle'],
                'verify_tolerances': SPEC['verify_tolerances'], 'max_candidates': 8}
        outcome = ir.search(base)
        self.assertEqual(outcome['summary']['status'], 'no_candidate')
        self.assertEqual(outcome['summary']['space_size'], 0)
        committed = json.loads((ROOT / 'evidence/e060-synthesis/result.json').read_text())
        self.assertEqual(committed['summary']['verified'], result['summary']['verified'])
        self.assertEqual(sorted(tuple(r['chains'][0]) for r in committed['verified']), chains)

    def test_malformed_specs_fail_closed(self):
        with self.assertRaises(ValueError):
            synthesis.build({**SPEC, 'schema_version': 2}, None)
        bad = json.loads(json.dumps(SPEC))
        bad['grammar']['depth_max'] = 4
        with self.assertRaises(ValueError):
            synthesis.build(bad, None)
        bad = json.loads(json.dumps(SPEC))
        bad['grammar']['stage_ratios'] = [-2, 1]
        with self.assertRaises(ValueError):
            synthesis.build(bad, None)
        bad = json.loads(json.dumps(SPEC))
        bad['samples_per_output_cycle'] = 8
        with self.assertRaises(ValueError):
            synthesis.build(bad, None)
        bad = json.loads(json.dumps(SPEC))
        bad['requirement']['outputs'][0]['kind'] = 'cam'
        with self.assertRaises(ValueError):
            synthesis.build(bad, None)


if __name__ == '__main__':
    unittest.main()
