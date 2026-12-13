import unittest
from mechforge.beam_fem import solve,search


class BeamTests(unittest.TestCase):
    def test_simple_center(self):
        L,E,I,P=.3,200e9,1e-8,100.
        s=dict(length_m=L,young_pa=E,second_moment_m4=I,elements=4,support='simple',point_loads=[dict(x_m=L/2,force_n=-P)])
        r=search(s); self.assertAlmostEqual(r['winner']['max_nodal_deflection_m'],P*L**3/(48*E*I),places=12)
        for reaction in r['winner']['support_reactions']: self.assertAlmostEqual(reaction['value'],P/2,places=8)
    def test_uniform_and_cantilever(self):
        s=dict(length_m=1.,young_pa=1000.,second_moment_m4=.01,elements=8,support='simple',point_loads=[],uniform_load_n_m=-2.)
        self.assertAlmostEqual(solve(s)['max_nodal_deflection_m'],5*2/(384*10),places=12)
        s.update(support='cantilever',uniform_load_n_m=0.,point_loads=[dict(x_m=1.,force_n=-2.)])
        self.assertAlmostEqual(solve(s)['max_nodal_deflection_m'],2/30,places=12)
    def test_off_center_and_energy(self):
        s=dict(length_m=1.,young_pa=1000.,second_moment_m4=.01,elements=4,support='simple',point_loads=[dict(x_m=.3,force_n=-2.)])
        r=solve(s); i=r['nodes_m'].index(.3)
        self.assertAlmostEqual(r['displacement_m'][i],-2*.3**2*.7**2/(3*10),places=12)
        self.assertLess(r['energy_error_j'],1e-10)
