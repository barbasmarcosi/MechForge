import json
import math
import tempfile
import unittest
from pathlib import Path
from mechforge.drivetrain import gear_pair, screen, stage_loads
from mechforge.actuation import capacity, periodic
from mechforge.physical_examples import example


class PhysicalTests(unittest.TestCase):
    def test_gear_geometry(self):
        g=gear_pair(-2,20,.002)
        self.assertEqual(g['teeth'],[40,20]); self.assertAlmostEqual(g['center_distance_m'],.06)
        self.assertAlmostEqual(g['root_clearance_m'],.0005)
        self.assertAlmostEqual(g['contact_ratio'],1.63518596357146,places=3)
        self.assertEqual(g['minimum_teeth'],18)
        with self.assertRaises(ValueError): gear_pair(2,20,.002)
    def test_force_and_undercut_filters(self):
        s=example()['gear']; stage={'ratio':-2,'cases':[{'peak_driven_torque_nm':.3}]}
        r=screen(stage,s); self.assertEqual(r['winner']['teeth'],[36,18])
        self.assertTrue(all('undercut_screen' in x['failures'] for x in r['candidates'] if x['teeth'][1]==12))
        self.assertAlmostEqual(r['winner']['factored_tangential_force_n'],100.)
        self.assertIsNone(screen(stage,{**s,'allowable_mesh_force_n':1})['winner'])
    def test_motor_envelope(self):
        m=example()['motors'][1]; self.assertAlmostEqual(capacity(m,math.pi*10),0.)
        self.assertAlmostEqual(capacity(m,math.pi*3),1.4)
    def test_integrated_gate_and_manifest(self):
        from mechforge.run import execute,verify
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run'; m=execute(dict(schema_version=1,task='physical_screen',spec=example()),out)
            self.assertEqual(m['status'],'candidate_found'); self.assertTrue(verify(out)['valid'])
            r=json.loads((out/'result.json').read_text()); w=r['winner']
            self.assertEqual(w['motor_id'],'large'); self.assertEqual(w['candidate']['stage_ratios'],[-2])
            self.assertTrue(any('loaded:motoring_peak' in c['failures'] for c in r['candidates']))
            self.assertEqual(w['startup']['failures'],[])
            self.assertGreater(w['startup']['refined']['revolutions'],.1)
            self.assertLess(w['startup']['refinement_delta']['rpm'],.1)

    def test_periodic_spec_and_short_run(self):
        from mechforge.physical import search
        ex=example(); w=search(ex)['winner']; case=next(c for c in ex['compiler']['cases'] if c['id']=='loaded')
        motor=ex['motors'][1]
        good=dict(dt_s=.002,segment_steps=100,segments=1,phases_deg=[0],speed_tolerance_fraction=.25,max_cycle_change_fraction=.01,
                  max_phase_spread_fraction=.01,max_energy_error_j=.001,max_refinement_fraction=.01)
        with self.assertRaises(ValueError): periodic(w['mechanism'],case,motor,{**good,'phases_deg':[0,0]})
        with self.assertRaises(ValueError): periodic(w['mechanism'],case,motor,{**good,'segments':11})
        # 0.2 s is far too short for two revolutions: the gate must say so instead of passing
        r=periodic(w['mechanism'],case,motor,good)
        self.assertIn('phase0:too_few_revolutions',r['failures'])

