import math
import unittest
from mechforge.shaft import evaluate,search
from mechforge.shaft_examples import example


class ShaftTests(unittest.TestCase):
    def test_center_load_analytical(self):
        s=example(dict(factored_tangential_force_n=100.,factored_radial_force_n=0.,pitch_radius_m=[.01,.005]))
        s['torques']=[dict(x_m=0.,torque_nm=0.),dict(x_m=.015,torque_nm=0.)]
        d=.006; m=evaluate(s,d); I=math.pi*d**4/64
        self.assertEqual(m['support_loads_n'],[50.,50.])
        self.assertAlmostEqual(m['peak_bending_nm'],100*.03/4)
        self.assertAlmostEqual(m['peak_deflection_m'],100*.03**3/(48*200e9*I),places=12)
        self.assertAlmostEqual(m['peak_von_mises_pa'],32*(100*.03/4)/(math.pi*d**3))
        self.assertAlmostEqual(m['required_ball_bearing_C_n'][0],50*(10000*60*180/1e6)**(1/3))
    def test_torsion_analytical(self):
        s=example(dict(factored_tangential_force_n=100.,factored_radial_force_n=0.,pitch_radius_m=[.01,.005])); s['radial_loads'][0]['force_n']=[0,0]
        m=evaluate(s,.006); self.assertAlmostEqual(m['peak_von_mises_pa'],math.sqrt(3)*16*.5/(math.pi*.006**3))
        s['torques'][1]['torque_nm']=0.
        with self.assertRaises(ValueError): evaluate(s,.006)
    def test_search_and_combined_forces(self):
        s=example(dict(factored_tangential_force_n=105.56021044871699,factored_radial_force_n=38.420774526209144,pitch_radius_m=[.009,.0045]))
        r=search(s); self.assertIn('nominal_stress',r['candidates'][0]['failures']); self.assertEqual(r['winner']['diameter_m'],.005)
        s['limits']['max_von_mises_pa']=1.; self.assertIsNone(search(s)['winner'])
    def test_run_contract(self):
        import tempfile
        from pathlib import Path
        from mechforge.run import execute,verify
        s=example(dict(factored_tangential_force_n=105.56,factored_radial_force_n=38.42,pitch_radius_m=[.009,.0045]))
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'shaft'; m=execute(dict(schema_version=1,task='shaft_screen',spec=s),out)
            self.assertEqual(m['status'],'candidate_found'); self.assertTrue(verify(out)['valid'])
