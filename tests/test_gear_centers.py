"""The operating mesh recovers the baseline and responds to changes in centers."""
import json
from pathlib import Path
import unittest

from mechforge.drivetrain import gear_pair
from mechforge.gear_centers import operating_mesh

ROOT = Path(__file__).parents[1]


class GearCenters(unittest.TestCase):
    def test_recovers_archived_nominal_contact_and_tangential_force(self):
        run = ROOT / 'evidence/e028-transmission/run2/1_stage/result.json'
        gear = json.loads(run.read_bytes())['winner']['gear']
        torque = gear['factored_tangential_force_n'] * gear['pitch_radius_m'][1]
        mesh = operating_mesh(gear, gear['center_distance_m'], torque)
        self.assertAlmostEqual(mesh['contact_ratio'], gear['contact_ratio'], places=12)
        self.assertAlmostEqual(mesh['working_pressure_angle_deg'], gear['pressure_angle_deg'], places=12)
        self.assertAlmostEqual(mesh['radial_force_n'], gear['factored_radial_force_n'], places=12)

    def test_working_center_changes_mesh_without_changing_the_ratio(self):
        gear = gear_pair(-2, 18, .0005)
        mesh = operating_mesh(gear, .01352, .475)
        self.assertGreater(mesh['working_pressure_angle_deg'], 20.)
        self.assertLess(mesh['contact_ratio'], gear['contact_ratio'])
        r1, r2 = mesh['working_pitch_radii_m']
        self.assertAlmostEqual(r1/r2, 2.)
        self.assertAlmostEqual(r2*mesh['tangential_force_n'], .475)
