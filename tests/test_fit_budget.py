"""The bore interval checks diametral insertion and radial clearance separately."""
import json
from pathlib import Path
import unittest

from mechforge.fit_budget import bore_window, search

ROOT = Path(__file__).parents[1]
SPEC = json.loads((ROOT / 'examples/gear-bore-budget.json').read_bytes())['spec']


class FitBudget(unittest.TestCase):
    def test_radial_and_diametral_terms_constrain_different_ends(self):
        baseline, entry, radial = [bore_window(5.009, 4.992, .009, scenario) for scenario in SPEC['scenarios']]
        self.assertEqual(baseline['status'], 'window_exists')
        self.assertAlmostEqual(baseline['max_bore_mm_exclusive'], 5.010, places=12)
        self.assertAlmostEqual(entry['min_bore_mm'] - baseline['min_bore_mm'], .002, places=12)
        self.assertAlmostEqual(baseline['max_bore_mm_exclusive'] - radial['max_bore_mm_exclusive'], .002, places=12)
        self.assertEqual([entry['status'], radial['status']], ['empty_window', 'empty_window'])

    def test_budget_reconciles_the_two_archived_models(self):
        result = search(SPEC)
        self.assertAlmostEqual(result['gear_clearance_lower_bound_mm'], .009071804211, places=12)
        self.assertAlmostEqual(result['entry_margin_at_modeled_bore_mm'], -.009, places=12)
        ideal, entry, radial = result['scenarios']
        self.assertAlmostEqual(ideal['signed_width_mm'], .001143608422, places=12)
        self.assertEqual([entry['status'], radial['status']], ['empty_window', 'empty_window'])

    def test_failed_source_and_non_nominal_sweep_cannot_be_used(self):
        with self.assertRaisesRegex(ValueError, 'integrity'):
            search({**SPEC, 'clearance_manifest_sha256': '0'*64})
        with self.assertRaisesRegex(ValueError, 'nominal'):
            search({**SPEC, 'clearance_pair': '2_gears:reduced_center'})
