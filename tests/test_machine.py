"""Fail-closed states on the versioned Requirements-to-Machine entry point."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mechforge.run import execute, verify

ROOT = Path(__file__).parents[1]
REQUEST = json.loads((ROOT / 'examples/requirements-to-machine.json').read_bytes())


class Machine(unittest.TestCase):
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
