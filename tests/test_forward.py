import math
import unittest
from mechforge.forward import simulate
from mechforge.planar_examples import body,joint,spec,geared_yoke


def request(graph,dt=.005,steps=100,torque=0.,damping=0.,omega=0.):
    return dict(mechanism=graph,dt_s=dt,steps=steps,motor_torque_nm=torque,motor_damping_nms=damping,initial_omega_rad_s=omega)


class ForwardTests(unittest.TestCase):
    def test_constant_inertia_and_torque(self):
        g=spec([body('crank',0,0,0,1,.02)],[joint('revolute','ground','crank',[0,0],[0,0])]); g['gravity_m_s2']=[0,0]
        r=simulate(request(g,torque=.04,omega=1.)); t=.5
        self.assertAlmostEqual(r['summary']['final_omega_rad_s'],1+2*t,places=12)
        self.assertAlmostEqual(r['summary']['final_theta_rad'],t+t*t,places=12)
        self.assertLess(r['summary']['max_energy_balance_error_j'],1e-12)
    def test_pendulum_gravity(self):
        g=spec([body('crank',.1,0,0,1,.0033333333333333335)],[joint('revolute','ground','crank',[0,0],[-.1,0])])
        a=simulate(request(g,dt=.005,steps=80)); b=simulate(request(g,dt=.0025,steps=160))
        self.assertAlmostEqual(a['rows'][0]['alpha_rad_s2'],-9.81*.1/(.01+.0033333333333333335),places=9)
        self.assertLess(a['summary']['max_energy_balance_error_j'],1e-5)
        self.assertLess(abs(a['summary']['final_theta_rad']-b['summary']['final_theta_rad']),1e-5)
    def test_damped_geared_yoke(self):
        r=simulate(request(geared_yoke(),dt=.001,steps=100,torque=.2,damping=.01,omega=1.))
        self.assertLess(r['summary']['max_energy_balance_error_j'],1e-6)
        for row in r['rows']:
            self.assertAlmostEqual(row['q'][-3],.02*math.cos(2*row['theta_rad']),places=9)
    def test_large_step_rejected(self):
        g=spec([body('crank',0,0,0,1,.02)],[joint('revolute','ground','crank',[0,0],[0,0])]); g['gravity_m_s2']=[0,0]
        with self.assertRaises(ValueError): simulate(request(g,dt=.02,steps=1,omega=100))
    def test_run_interface(self):
        import tempfile
        from pathlib import Path
        from mechforge.run import execute,verify
        g=spec([body('crank',0,0,0,1,.02)],[joint('revolute','ground','crank',[0,0],[0,0])]); g['gravity_m_s2']=[0,0]
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'forward'; m=execute(dict(schema_version=1,task='forward_graph',spec=request(g,torque=.04)),out)
            self.assertEqual(m['status'],'trajectory_solved'); self.assertIn('forward.py',m['source_sha256']); self.assertTrue(verify(out)['valid'])
