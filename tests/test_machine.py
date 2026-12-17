"""Fail-closed states on the versioned Requirements-to-Machine entry point."""
import json
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mechforge.run import execute, verify

ROOT = Path(__file__).parents[1]
REQUEST = json.loads((ROOT / 'examples/requirements-to-machine.json').read_bytes())
TYPED = json.loads((ROOT / 'examples/requirements-to-machine-typed.json').read_bytes())


class Machine(unittest.TestCase):
    def test_complete_budget_does_not_propose_a_failed_candidate(self):
        from mechforge.machine import _verify_shortlist

        candidate = {'samples': 72, 'case': {}}
        synthesis = {'finalists': [candidate], 'summary': {'verified': 2}, 'backend': {}}
        result = {'stages': []}

        def reject(spec, out, synthesis, local, winner, comparisons, cad_path):
            local['winner'] = winner
            return 'failed'

        with TemporaryDirectory() as folder, patch('mechforge.machine._chrono'), patch(
                'mechforge.machine._verify_candidate', side_effect=reject):
            status = _verify_shortlist({}, Path(folder), synthesis, result)
            self.assertTrue((Path(folder) / result['complete_attempts'][0]['evidence']).is_file())
        self.assertEqual(status, 'budget_exhausted')
        self.assertIsNone(result['winner'])
        self.assertIsNone(result['selected_candidate_rank'])

    def test_required_link_fem_cannot_skip_unverified_load_transfer(self):
        from mechforge.machine import _link_fem

        with patch('mechforge.link_fem.analyze_machine') as analyze:
            stage = _link_fem(Path('.'), {}, {}, {'status': 'failed'})
        self.assertEqual(stage['status'], 'verification_pending')
        analyze.assert_not_called()

    def test_failed_link_fem_blocks_machine_acceptance(self):
        from mechforge.machine import _link_fem

        spec = {'link_structure': {'body': 'rod_a'}}
        result = {}
        structural = {'backend': {'ccx': 'test'}, 'summary': {'status': 'checks_failed'}}
        with TemporaryDirectory() as folder:
            out = Path(folder)
            (out / 'link-fem').mkdir()
            with patch('mechforge.link_fem.analyze_machine', return_value=structural):
                stage = _link_fem(out, spec, result, {'status': 'verified'})
            self.assertEqual(stage['status'], 'failed')
            self.assertEqual(json.loads((out / stage['evidence']).read_bytes()), structural)

    def test_typed_family_rejects_unconsumed_requirements(self):
        from copy import deepcopy
        from mechforge.machine import search

        with TemporaryDirectory() as folder:
            request = deepcopy(TYPED['spec'])
            request['design']['requirement']['outputs'][-1]['clearance_mm'] = 1.
            result = search(request, folder)
            self.assertEqual(result['summary']['status'], 'unsupported')
            self.assertIn('clearance_mm', result['stages'][-1]['reason'])

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_typed_package_realizes_all_bodies_and_keeps_output_ports_virtual(self):
        from mechforge.machine import _run

        def run(task, spec, folder):
            if task == 'chrono_dynamics':
                self.assertEqual(spec['samples'], 144)
                self.assertIn({'body': 'stage_-2', 'wrench_com': [0., 0., .05]}, spec['mechanism']['loads'])
                return {'summary': {'status': 'comparison_passed'}}
            return _run(task, spec, folder)

        with TemporaryDirectory() as folder, patch('mechforge.machine._run', side_effect=run):
            out = Path(folder) / 'typed'
            spec = {k: v for k, v in TYPED['spec'].items() if k != 'load_balance'}
            spec['required_checks'] = ['chrono']
            manifest = execute({**TYPED, 'spec': spec}, out)
            self.assertEqual(manifest['status'], 'verified')
            self.assertTrue(verify(out)['valid'])
            result = json.loads((out / 'result.json').read_bytes())
            bom = json.loads((out / 'bom.json').read_bytes())
            self.assertEqual({p['id'] for p in bom}, set(result['package']['mass_properties']))
            self.assertNotIn('shaft', {p['id'] for p in bom})
            for row in bom:
                self.assertTrue((out / row['step']).is_file())
                loaded = result['package']['mass_properties'][row['id']]
                self.assertAlmostEqual(loaded['mass_kg'], row['mass_kg'], places=9)
                self.assertAlmostEqual(loaded['inertia_kg_m2'], row['inertia_kg_m2'], places=12)
                self.assertAlmostEqual(loaded['center_mm'][0], row['pose_planar_si'][0]*1000, places=5)
                self.assertAlmostEqual(loaded['center_mm'][1], row['pose_planar_si'][1]*1000, places=5)
            self.assertTrue((out / result['package']['assembly_step']).is_file())

    def test_incomplete_and_unsupported_requests_produce_verifiable_records(self):
        with TemporaryDirectory() as folder:
            for spec, status in (({}, 'insufficient_data'),
                                 ({**REQUEST['spec'], 'family': 'undeclared'}, 'unsupported')):
                out = Path(folder) / status
                manifest = execute({**REQUEST, 'spec': spec}, out)
                self.assertEqual(manifest['status'], status)
                self.assertTrue(verify(out)['valid'])

    def test_backend_absence_and_required_unsupported_checks_block_acceptance(self):
        from mechforge.machine import search

        body = {'id': 'crank', 'mass_kg': 1., 'inertia_kg_m2': 2., 'pose': [0, 0, 0]}
        winner = {'mechanism': {'bodies': [body]}, 'properties': {'crank': body}, 'output_cycles': 1}
        synthesis = {'winner': winner, 'candidates': [], 'backend': {},
                     'step': {'parts': ['crank'], 'solids': 1}}
        with TemporaryDirectory() as folder:
            for raw, required, status in (
                ('backend_unavailable', ['chrono'], 'backend_unavailable'),
                ('comparison_passed', ['chrono', 'assembly_clearance'], 'unsupported'),
            ):
                comparison = {'summary': {'status': raw}}
                with patch('mechforge.machine._run', side_effect=[synthesis, comparison, comparison]):
                    result = search({**REQUEST['spec'], 'required_checks': required}, folder)
                self.assertEqual(result['summary']['status'], status)
                self.assertTrue(result['summary']['design_proposed'])

    def test_comparison_failure_retries_a_finalist_with_the_original_gates(self):
        from mechforge.machine import search

        body = {'id': 'crank', 'mass_kg': 1., 'inertia_kg_m2': 2., 'pose': [0, 0, 0]}
        first = {'mechanism': {'bodies': [body]}, 'properties': {'crank': body},
                 'output_cycles': 1, 'converter': 'yoke'}
        second = {**first, 'converter': 'slider_crank'}
        step = {'parts': ['crank'], 'solids': 1}
        synthesis = {'winner': first, 'finalists': [first, second], 'candidates': [], 'backend': {}, 'step': step}
        failure = {'summary': {'status': 'comparison_failed'}}
        success = {'summary': {'status': 'comparison_passed'}}
        spec = {**REQUEST['spec'], 'max_independent_candidates': 2}
        with TemporaryDirectory() as folder, patch(
            'mechforge.machine._run', side_effect=[synthesis, failure, success, success, success]
        ) as runner, patch('mechforge.compiler.export_winner', return_value=step) as export:
            result = search(spec, folder)
            self.assertEqual(result['summary']['status'], 'verified')
            self.assertEqual(result['winner']['converter'], 'slider_crank')
            self.assertEqual(result['independent_attempts'][0]['checks'][0]['status'], 'failed')
            self.assertEqual(export.call_args.args[0]['winner'], second)
            for call in runner.call_args_list[1:]:
                self.assertEqual(call.args[1]['tolerances'], spec['chrono']['tolerances'])
            self.assertEqual(json.loads((Path(folder) / 'bom.json').read_bytes())[0]['step'],
                             'candidate-02/cad/crank.step')
