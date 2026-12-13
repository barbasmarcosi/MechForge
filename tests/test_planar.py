import copy
import math
import unittest
import numpy as np
from mechforge.planar import Mechanism
from mechforge.planar_examples import fourbar,reciprocation,geared_yoke


class PlanarTests(unittest.TestCase):
    def test_fourbar_against_geometry(self):
        m=Mechanism(fourbar()); r=m.simulate(60,360)
        for row in r['rows']:
            t=row['theta_rad']; a=np.array([.025*math.cos(t),.025*math.sin(t)]); g=np.array([.1,0]); v=g-a; d=np.linalg.norm(v); x=(.11**2-.055**2+d*d)/(2*d); y=math.sqrt(.11**2-x*x); b=a+(x*v+y*np.array([-v[1],v[0]]))/d
            np.testing.assert_allclose(row['q'][6:8],(g+b)/2,atol=1e-11,rtol=0)
        self.assertLess(r['summary']['max_power_error_w'],1e-10)
    def test_linear_architectures(self):
        for kind in ('slider_crank','scotch_yoke'):
            m=Mechanism(reciprocation(kind)); r=m.simulate(120,360); omega=4*math.pi
            for row in r['rows']:
                t=row['theta_rad']; s,c=math.sin(t),math.cos(t); x=.02*c; v=-.02*s; a=-.02*c
                if kind=='slider_crank':
                    q=math.sqrt(.06**2-.02**2*s*s); x+=q; v-=.02**2*s*c/q; a-=.02**2*(c*c-s*s)/q+.02**4*s*s*c*c/q**3
                np.testing.assert_allclose([row['q'][-3],row['v'][-3],row['a'][-3]],[x,v*omega,a*omega**2],atol=1e-9,rtol=0)
            self.assertLess(r['summary']['max_power_error_w'],1e-10)
    def test_derivatives_independent(self):
        m=Mechanism(fourbar()); q=m.initial; v=np.linspace(-.2,.3,m.n); h=1e-5; f,J,b=m.equations(q,0,v)
        l=m.equations(q-h*v,0)[0]; r=m.equations(q+h*v,0)[0]
        np.testing.assert_allclose(J@v,(r-l)/(2*h),atol=1e-9)
        np.testing.assert_allclose(b,(r+l-2*f)/h**2,atol=1e-6)
    def test_reject_bad_graphs(self):
        s=fourbar(); s['joints'].pop()
        with self.assertRaises(ValueError): Mechanism(s)
        s=fourbar(); s['joints'][1]=copy.deepcopy(s['joints'][0])
        with self.assertRaises(ValueError): Mechanism(s).simulate(60,72)
        s=fourbar(); s['bodies'][1]['pose'][0]+=.001
        with self.assertRaises(ValueError): Mechanism(s).simulate(60,72)

    def test_composed_transmission(self):
        m=Mechanism(geared_yoke()); r=m.simulate(60,360); omega=2*math.pi
        for row in r['rows']:
            t=row['theta_rad']; np.testing.assert_allclose([row['q'][-3],row['v'][-3],row['a'][-3]],[.02*math.cos(2*t),-.04*omega*math.sin(2*t),-.08*omega**2*math.cos(2*t)],atol=1e-9,rtol=0)
        self.assertLess(r['summary']['max_power_error_w'],1e-10)
    def test_torque_against_energy_difference(self):
        for s in (fourbar(),reciprocation('slider_crank'),reciprocation('scotch_yoke'),geared_yoke()):
            m=Mechanism(s); r=m.simulate(60,72); omega=2*math.pi
            force=m.external.copy()
            for i in range(0,m.n,3): force[i:i+2]+=m.mass[i]*m.gravity
            rhs=np.zeros(m.n); rhs[-1]=omega
            for row in r['rows'][::9]:
                t=row['theta_rad']; q=np.array(row['q']); h=1e-5
                def energy(a):
                    p,*_=m.position(a,q); _,J,_=m.equations(p,a); v,_=m.solve_linear(J,rhs)
                    return .5*(m.mass*v)@v-force@p
                self.assertAlmostEqual(row['driver_torque_nm'],(energy(t+h)-energy(t-h))/(2*h),places=7)
