import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path

@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ('cadquery','numpy')), 'optional CAD/dynamics dependencies unavailable')
class PipelineTests(unittest.TestCase):
    def test_plate_mass_and_inertia(self):
        from mechforge.pipeline import plate
        L,w,t,h,d=25,12,3,6,2700
        p,_=plate(L,w,t,h,d)
        r=w/2; a=h/2
        area=L*w+math.pi*r*r-2*math.pi*a*a
        # rectangle + two semicircles translated from their circle centers - two holes
        J=L*w*(L*L+w*w)/12+math.pi*r**4/2+math.pi*r*r*L*L/4+4*L*r**3/3-2*(math.pi*a**4/2+math.pi*a*a*L*L/4)
        self.assertAlmostEqual(p['mass_kg'],area*t*d*1e-9,places=12)
        self.assertAlmostEqual(p['inertia_kg_m2'],J*t*d*1e-15,places=12)
    def test_clearance_bound_and_collision(self):
        from mechforge.pipeline import clearance
        from mechforge.fourbar import Design
        d=Design(100,30,100,65)
        coarse=clearance(d,12,5.8,1,3,180)
        dense=clearance(d,12,5.8,1,3,3600)
        self.assertLessEqual(coarse['continuous_lower_mm'],dense['sampled_mm'])
        self.assertLess(clearance(d,200,5.8,1,3,180)['continuous_lower_mm'],0)
    def test_end_to_end(self):
        from mechforge.pipeline import search,export_winner
        spec=json.loads((Path(__file__).parents[1]/'examples/pipeline.json').read_text())
        result=search(spec)
        self.assertEqual(result['examined'],720)
        self.assertEqual(result['coarse_accepted'],2)
        self.assertEqual(result['winner']['design_mm'],dict(ground=100,crank=30,coupler=100,rocker=65))
        self.assertLess(result['winner']['peak_torque_nm'],0.08)
        self.assertTrue(any('peak_torque_nm' in c['failures'] for c in result['candidates']))
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(export_winner(result,folder)['solids'],8)
    def test_impossible_and_invalid(self):
        from mechforge.pipeline import search
        spec=json.loads((Path(__file__).parents[1]/'examples/pipeline.json').read_text())
        spec['kinematics'].update(crank_options_mm=[30],coupler_options_mm=[100],rocker_options_mm=[65])
        spec['limits']['peak_torque_nm']=1e-8
        self.assertIsNone(search(spec)['winner'])
        with self.assertRaises(ValueError): search({**spec,'pin_mm':spec['hole_mm']})
