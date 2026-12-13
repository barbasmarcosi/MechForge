import json, unittest
from pathlib import Path
from mechforge.fourbar import Design
from mechforge.verify import exact_metrics, verify

class VerificationTests(unittest.TestCase):
    def test_domain(self):
        with self.assertRaises(ValueError): exact_metrics(Design(100,30,70,60))
    def test_exact_vs_dense(self):
        d=Design(100,25,110,55)
        self.assertAlmostEqual(exact_metrics(d)['rocker_sweep_deg'],d.metrics(72000)['rocker_sweep_deg'],places=6)
    def test_grid(self):
        spec=json.loads((Path(__file__).parents[1]/'examples/fourbar.json').read_text())
        r=verify(spec)
        self.assertEqual(r['checked'],170)
        self.assertEqual(r['excluded'],10)
        self.assertEqual(r['exact_accepted'],9)
        self.assertEqual(r['acceptance_disagreements'],[])
        self.assertLess(r['max_sampled_sweep_error_deg'],0.02)
