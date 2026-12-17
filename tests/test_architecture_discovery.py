import json
from pathlib import Path
import unittest

from mechforge import synthesis


class ArchitectureDiscovery(unittest.TestCase):
    def test_shared_budget_covers_transmission_and_converter_choices(self):
        root = Path(__file__).resolve().parents[1]
        spec = json.loads((root / 'examples/machine-architecture-discovery-yoke.json').read_bytes())['spec']
        design = {'schema_version': 1, **spec['design'], 'max_candidates': 5}
        with self.assertRaisesRegex(ValueError, 'Candidate budget exceeded'):
            synthesis.search(design)

    def test_required_pin_excludes_the_slotted_joint_before_acceptance(self):
        root = Path(__file__).resolve().parents[1]
        spec = json.loads((root / 'examples/machine-architecture-discovery-incompatible.json').read_bytes())['spec']
        design = {'schema_version': 1, **spec['design'],
                  'physical_topology': {'rod_bodies': [], 'revolute_pairs': [['crank_a', 'rod_a']]}}
        result = synthesis.search(design)
        self.assertIsNone(result['winner'])
        self.assertIn(['required_revolute:crank_a->rod_a'],
                      [candidate['failures'] for candidate in result['candidates']])
