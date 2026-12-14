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
