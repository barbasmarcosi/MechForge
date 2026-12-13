import math
import unittest
from importlib.util import find_spec
from mechforge.external import METRICS, probe, search


def request(pendulum=False):
    length = .1 if pendulum else 0.
    g = {'schema_version':1,'bodies':[{'id':'crank','pose':[length,0,0],'mass_kg':1.,'inertia_kg_m2':.02}],
         'joints':[{'kind':'revolute','a':'ground','b':'crank','anchor_a_m':[0,0],'anchor_b_m':[-length,0]}],
         'driver_body':'crank','length_scale_m':.1,'gravity_m_s2':[0,-9.81 if pendulum else 0]}
    return {'forward':{'mechanism':g,'dt_s':.002,'steps':100,'motor_torque_nm':.04,'motor_damping_nms':.01,'initial_omega_rad_s':1.},
            'tolerances':dict.fromkeys(METRICS,1e-6),'rtol':1e-10,'atol':1e-12}


@unittest.skipUnless(find_spec('scipy'), 'optional SciPy missing')
class ExternalTests(unittest.TestCase):
    def test_rotor_against_closed_form(self):
        r = search(request()); self.assertEqual(r['summary']['status'],'comparison_passed')
        t = .2; expected = 4-3*math.exp(-.5*t)
        self.assertAlmostEqual(r['external_rows'][-1]['v'][2],expected,places=10)
        self.assertAlmostEqual(r['external_rows'][-1]['q'][2],4*t-6*(1-math.exp(-.5*t)),places=10)
    def test_pendulum(self):
        r = search(request(True)); self.assertEqual(r['summary']['status'],'comparison_passed')
        self.assertAlmostEqual(r['external_rows'][0]['a'][2],(.04-.01-.981)/.03,places=9)
    def test_failed_comparison_is_not_success(self):
        s=request(True); s['tolerances']=dict.fromkeys(METRICS,1e-18)
        r=search(s); self.assertIsNone(r['winner']); self.assertTrue(r['summary']['failed_metrics'])
    def test_invalid_tolerances(self):
        s=request(); s['tolerances'].pop('work_j')
        with self.assertRaises(ValueError): search(s)
    def test_probe_is_not_execution(self):
        self.assertEqual(probe()['scipy']['status'],'module_found')
    def test_geared_yoke(self):
        s=request(); f=s['forward']; f.update(dt_s=.001,steps=100,motor_torque_nm=.2)
        f['mechanism']={'schema_version':1,'bodies':[
            {'id':'crank','pose':[.11,0,0],'mass_kg':.04,'inertia_kg_m2':.00002},
            {'id':'driven','pose':[.01,0,0],'mass_kg':.05,'inertia_kg_m2':.0000016666666666666669},
            {'id':'slider','pose':[.02,0,0],'mass_kg':.1,'inertia_kg_m2':.00001}],
            'joints':[
            {'kind':'revolute','a':'ground','b':'driven','anchor_a_m':[0,0],'anchor_b_m':[-.01,0]},
            {'kind':'point_on_line','a':'slider','b':'driven','anchor_a_m':[0,0],'anchor_b_m':[.01,0],'axis_a':[0,1]},
            {'kind':'prismatic','a':'ground','b':'slider','anchor_a_m':[0,0],'anchor_b_m':[0,0],'axis_a':[1,0],'relative_angle_rad':0},
            {'kind':'revolute','a':'ground','b':'crank','anchor_a_m':[.1,0],'anchor_b_m':[-.01,0]},
            {'kind':'angle_ratio','a':'crank','b':'driven','ratio':-2,'offset_rad':0}],
            'driver_body':'crank','length_scale_m':.1,'gravity_m_s2':[0,-9.81],
            'loads':[{'body':'slider','wrench_com':[15,0,0]}]}
        s['tolerances'].update(acceleration_m_s2=.003,alpha_rad_s2=.05,position_m=1e-5,angle_rad=.0001,velocity_m_s=.0001,omega_rad_s=.005,work_j=.0001)
        r=search(s); self.assertEqual(r['summary']['status'],'comparison_passed',r['summary'])
        for row in r['external_rows']:
            self.assertAlmostEqual(row['q'][6],.02*math.cos(2*row['q'][2]),places=8)
    def test_run_contract(self):
        import tempfile
        from pathlib import Path
        from mechforge.run import execute, verify
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'comparison'
            m=execute({'schema_version':1,'task':'external_dynamics','spec':request()},out)
            self.assertEqual(m['status'],'comparison_passed')
            self.assertIn('external.py',m['source_sha256'])
            self.assertTrue(verify(out)['valid'])
            s=request(True); s['tolerances']=dict.fromkeys(METRICS,1e-18)
            out2=Path(folder)/'failed'; m=execute({'schema_version':1,'task':'external_dynamics','spec':s},out2)
            self.assertEqual(m['status'],'comparison_failed'); self.assertTrue(verify(out2)['valid'])
