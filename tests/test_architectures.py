import json
import math
import unittest
from pathlib import Path
from mechforge.architectures import motion,search

class ArchitectureTests(unittest.TestCase):
    def test_motion_derivatives(self):
        h=1e-4
        for kind,rod in [('scotch_yoke',None),('slider_crank',60)]:
            for t in (0.,0.7,1.5,3.,5.):
                x,v,a=motion(kind,20,rod,t)
                l=motion(kind,20,rod,t-h)[0]; r=motion(kind,20,rod,t+h)[0]
                self.assertAlmostEqual(v,(r-l)/(2*h),places=6)
                self.assertAlmostEqual(a,(r+l-2*x)/h**2,places=5)
            self.assertAlmostEqual(motion(kind,20,rod,0)[0]-motion(kind,20,rod,math.pi)[0],40)
    def test_architecture_switch(self):
        path=Path(__file__).parents[1]/'examples'
        a=search(json.loads((path/'reciprocation.json').read_text()))
        b=search(json.loads((path/'reciprocation-asymmetric.json').read_text()))
        self.assertEqual(a['winner']['architecture'],'scotch_yoke')
        self.assertEqual(b['winner']['architecture'],'slider_crank')
        self.assertEqual(b['winner']['rod_mm'],60)
        self.assertTrue(any('singular_geometry' in r['failures'] for r in b['candidates']))
    def test_infeasible_and_refinement(self):
        spec=json.loads((Path(__file__).parents[1]/'examples/reciprocation-asymmetric.json').read_text())
        a=search(spec)['winner']; b=search({**spec,'samples':2880})['winner']
        self.assertAlmostEqual(a['peak_torque_nm'],b['peak_torque_nm'],places=5)
        spec['limits']['peak_torque_nm']=0.001
        self.assertIsNone(search(spec)['winner'])
