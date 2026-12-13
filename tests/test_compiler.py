import importlib.util
import math
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ('cadquery','numpy')), 'CAD/dynamics dependencies unavailable')
class CompilerTests(unittest.TestCase):
    def test_cad_mass_and_inertia(self):
        from mechforge.compiler import part
        L,W,T,D,rho=.046,.024,.004,.006,2700
        p,_=part('yoke',L,W,.056,T,D,rho)
        mass=rho*T*(W*.056-D*L)
        inertia=rho*T*(W*.056*(W*W+.056**2)-D*L*(D*D+L*L))/12
        self.assertAlmostEqual(p['mass_kg'],mass,places=12)
        self.assertAlmostEqual(p['inertia_kg_m2'],inertia,places=12)
    def test_geometry_changes_physics(self):
        from mechforge.compiler import compile_chain
        from mechforge.compiler_examples import requirements
        g=requirements()['geometry']
        _,small,_=compile_chain(.015,None,[],g); _,large,_=compile_chain(.02,None,[],g)
        self.assertGreater(large['slider']['mass_kg'],small['slider']['mass_kg'])
        self.assertGreater(large['crank']['inertia_kg_m2'],small['crank']['inertia_kg_m2'])
    def test_composed_four_cycles(self):
        from mechforge.compiler import compile_chain
        from mechforge.compiler_examples import requirements
        from mechforge.planar import Mechanism
        g,_,_=compile_chain(.02,None,[-2,-2],requirements()['geometry'])
        m=Mechanism(g); r=m.simulate(60,288)
        for row in r['rows']:
            self.assertAlmostEqual(row['q'][-3],.02*math.cos(4*row['theta_rad']),places=9)
        self.assertLess(r['summary']['max_power_error_w'],1e-10)
    def test_selection_and_infeasibility(self):
        from mechforge.compiler import search
        from mechforge.compiler_examples import requirements
        for speed,torque,expected in [(.1,2,[]),(.2,2,[-2]),(.4,2,[-2,-2]),(.4,.5,None)]:
            s=requirements(speed,torque); s['radius_options_m']=[.02]; s['converters']=['slider_crank']; s['cases']=s['cases'][:1]
            r=search(s); self.assertEqual(len(r['candidates']),3)
            if expected is None: self.assertIsNone(r['winner'])
            else:
                self.assertEqual(r['winner']['stage_ratios'],expected)
                self.assertEqual(r['winner']['converter'],'slider_crank')
                self.assertEqual(r['winner']['cases'][0]['summary']['samples'],144*abs(math.prod(expected)))
    def test_integrated_run(self):
        from mechforge.compiler_examples import requirements
        from mechforge.run import execute,verify
        s=requirements(.4); s['radius_options_m']=[.02]; s['converters']=['slider_crank']
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run'; m=execute(dict(schema_version=1,task='compiled_chain',spec=s),out)
            self.assertEqual(m['status'],'candidate_found'); self.assertIn('cad/assembly.step',m['artifacts_sha256'])
            self.assertEqual(len([k for k in m['artifacts_sha256'] if k.endswith('.step')]),6)
            self.assertTrue(verify(out)['valid'])
    def test_invalid_library(self):
        from mechforge.compiler import search
        from mechforge.compiler_examples import requirements
        s=requirements(); s['stage_ratios']=[0]
        with self.assertRaises(ValueError): search(s)
