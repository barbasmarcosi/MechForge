import math
import unittest
import numpy as np
from mechforge.assembly import attach, search
from mechforge.assembly_examples import request
from mechforge.compiler import compile_chain
from mechforge.drivetrain import gear_pair
from mechforge.planar import Mechanism


class AssemblyTests(unittest.TestCase):
    def test_mass_and_anchor_transform(self):
        s=request(); g,_,_=compile_chain(.02,.06,[-2],s['compiler']['geometry']); p=gear_pair(-2,18,.0005)
        a,props=attach(g,p,.005,s['geometry']); m=Mechanism(a)
        np.testing.assert_allclose(m.equations(m.initial,0.)[0],0.,atol=1e-12)
        self.assertAlmostEqual(a['bodies'][0]['pose'][0],-.0135)
        mass=7850*math.pi*(.009**2-.0025**2)*.004
        self.assertAlmostEqual(props[0]['gear_mass_kg'],mass)
        r=m.simulate(60,144)
        for row in r['rows']:
            theta=row['theta_rad']*2; x=.02*math.cos(theta)+math.sqrt(.06**2-(.02*math.sin(theta))**2)
            self.assertAlmostEqual(row['q'][-3],x,places=9)
    def test_feedback_and_gate(self):
        r=search(request()); w=r['winner']; self.assertIsNotNone(w)
        self.assertEqual(w['bore_m'],.005); self.assertIn('driver:nominal_stress',r['candidates'][0]['failures'])
        self.assertTrue(all(c['difference_m']<1e-9 for c in w['beam_crosscheck']))
        self.assertEqual(w['startup']['failures'],[])
    def test_infeasible(self):
        s=request(); s['diameters_m']=[.004]; self.assertIsNone(search(s)['winner'])
