import json,unittest
from pathlib import Path
from math import hypot,pi
from mechforge.fourbar import Design,synthesize
class FourBarTests(unittest.TestCase):
    def test_closure(self):
        d=Design(100,30,100,80)
        for i in range(72):
            a,b,_,_=d.pose(i*pi/36)
            self.assertAlmostEqual(hypot(b[0]-a[0],b[1]-a[1]),100)
            self.assertAlmostEqual(hypot(b[0]-100,b[1]),80)
    def test_infeasible(self):
        with self.assertRaises(ValueError): Design(100,60,20,30).metrics()
    def test_singularity(self):
        with self.assertRaises(ValueError): Design(100,30,70,60).metrics()
    def test_synthesis(self):
        spec=json.loads((Path(__file__).parents[1]/'examples/fourbar.json').read_text())
        r=synthesize(spec); self.assertEqual(r['examined'],180); self.assertGreater(r['accepted_count'],0)
        for c in r['candidates']:
            self.assertLessEqual(c['sweep_error_deg'],3); self.assertGreaterEqual(c['min_transmission_deg'],35)
            dense=Design(**c['design_mm']).metrics(7200)
            self.assertLess(abs(dense['rocker_sweep_deg']-c['rocker_sweep_deg']),0.02)
    def test_bad_length(self):
        with self.assertRaises(ValueError): Design(100,-1,80,80)
if __name__=='__main__': unittest.main()
