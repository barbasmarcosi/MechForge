import unittest
import math
from mechforge.stage import search
from mechforge.physical_examples import example


def request():
    p=example(); support=dict(span_m=.03,young_pa=200e9,life_hours=10000.,samples=100,limits=dict(max_von_mises_pa=100e6,max_deflection_m=20e-6,max_refinement_m=1e-8))
    return dict(schema_version=1,stage=dict(ratio=-2,cases=[dict(peak_driven_rpm=180.,peak_driven_torque_nm=.31668063134615104)]),gear=p['gear'],shaft=dict(driver=support,driven=support),diameters_m=[.004,.005,.006,.008])


class StageTests(unittest.TestCase):
    def test_coupled_redesign(self):
        r=search(request()); w=r['winner']; self.assertEqual(len(r['candidates']),36)
        self.assertEqual(w['bore_m'],.005); self.assertEqual(w['gear']['teeth'],[36,18]); self.assertEqual(len(w['shafts']),2)
        self.assertTrue(all(s['diameter_m']==w['bore_m'] and not s['failures'] for s in w['shafts']))
        self.assertTrue(any('driver:nominal_stress' in c['failures'] for c in r['candidates']))
        ft=w['gear']['factored_tangential_force_n']; fr=w['gear']['factored_radial_force_n']; d=w['bore_m']
        M=math.hypot(ft,fr)*.03/4; T=ft*w['gear']['pitch_radius_m'][0]
        self.assertAlmostEqual(w['shafts'][0]['peak_von_mises_pa'],math.hypot(32*M/(math.pi*d**3),math.sqrt(3)*16*T/(math.pi*d**3)))
    def test_no_solution(self):
        s=request(); s['diameters_m']=[.004]; s['gear']['max_center_distance_m']=.014
        self.assertIsNone(search(s)['winner'])
