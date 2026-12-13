"""E039 stage_moo: pymoo asks, MechForge evaluates on demand (optimization profile, optional)."""
import unittest

from mechforge import backends
from mechforge.complementary_examples import stage
from mechforge.moo import search

HAVE = backends.probe().get('optimization', {}).get('status') == 'available'


def spec(**kw):
    s = {'stage': stage(), 'grid': {'modules_m': [5e-4, 1e-3], 'driven_teeth': [12, 18, 20, 24], 'diameters_m': [4e-3, 5e-3]},
         'pymoo': {'seeds': [1], 'pop_size': 6, 'n_gen': 3}, 'reference': True, 'tolerances': {'hypervolume_ratio_min': .5}, 'timeout_s': 120}
    s.update(kw); return s


class Validation(unittest.TestCase):
    def test_rejects_bad_specs(self):
        with self.assertRaises(ValueError):
            search({k: v for k, v in spec().items() if k != 'reference'})
        with self.assertRaises(ValueError):
            search(spec(pymoo={'seeds': [1], 'pop_size': 2, 'n_gen': 3}))


@unittest.skipUnless(HAVE, 'optimization profile not installed')
class Loop(unittest.TestCase):
    def test_pymoo_asks_and_front_is_scored(self):
        r = search(spec())
        self.assertEqual(r['worker_run']['status'], 'executed')
        self.assertEqual(r['worker_run']['requests'], 3)  # one request per generation
        run = r['runs'][0]
        self.assertLessEqual(run['distinct_points_evaluated'], 16)
        self.assertTrue(run['all_front_feasible'])
        self.assertIn('hypervolume_ratio', run)


if __name__ == '__main__':
    unittest.main()
