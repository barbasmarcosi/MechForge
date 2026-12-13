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
    def test_declared_cad_gear_properties(self):
        s=request(); g,_,_=compile_chain(.02,.06,[-2],s['compiler']['geometry']); p=gear_pair(-2,18,.0005)
        base=dict(bore_m=.005,module_m=.0005,width_m=.004,density_kg_m3=7850.)
        props=[dict(base,teeth=36,mass_kg=.007,polar_inertia_kg_m2=3e-7,source='a'),dict(base,teeth=18,mass_kg=.0013,polar_inertia_kg_m2=1.8e-8,source='b')]
        _,out=attach(g,p,.005,s['geometry'],props)
        self.assertEqual([o['gear_mass_kg'] for o in out],[.007,.0013]); self.assertEqual([o['gear_source'] for o in out],['a','b'])
        with self.assertRaises(ValueError):  # no silent fallback to the annulus
            attach(g,p,.005,s['geometry'],props[:1])
        with self.assertRaises(ValueError):  # CAD for another bore does not apply
            attach(g,p,.004,s['geometry'],props)
    def test_infeasible(self):
        s=request(); s['diameters_m']=[.004]; self.assertIsNone(search(s)['winner'])
