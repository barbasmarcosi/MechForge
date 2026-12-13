"""E018 components (cq_warehouse, cad profile, optional)."""
import unittest

from mechforge import backends, components, gear_examples

HAVE = backends.probe().get('cq_warehouse', {}).get('status') == 'available'


class Validation(unittest.TestCase):
    def test_rejects_unknown_kind(self):
        spec = gear_examples.components_request()['spec']
        bad = dict(spec, items=[dict(spec['items'][0], kind='gear')])
        with self.assertRaises(ValueError):
            components.search(bad)


@unittest.skipUnless(HAVE, 'cad profile with cq_warehouse not installed')
class WithWarehouse(unittest.TestCase):
    def test_dimensions_match_and_ratings_withheld(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            r = components.search(gear_examples.components_request()['spec'], Path(tmp))
        dims = [c for c in r['checks'] if c['check'].endswith('_error_mm')]
        self.assertTrue(dims and all(c['passed'] for c in dims))
        bearing = next(c for c in r['components'] if c['kind'] == 'bearing')
        self.assertNotIn('C', bearing['dimensions'])
        self.assertIn('C', bearing['withheld_table_columns'])
        # Known upstream defect, kept visible: the bearing STEP does not round-trip.
        self.assertIn('bearing_625:step_reimport_volume_rel', r['summary']['failed_checks'])


if __name__ == '__main__':
    unittest.main()
