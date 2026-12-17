import math
import unittest

from mechforge.detailed_dynamics import _combine, reframe
from mechforge.joint_pins import _anchor


def element(mass, x, y, z, inertia):
    return {'mass_kg': mass, 'center_world_m': [x, y, z], 'inertia_kg_m2': inertia}


class DetailedDynamics(unittest.TestCase):
    def test_parallel_axis_about_z_uses_xy_separation(self):
        mass, center, inertia = _combine([element(2, 0, 0, 5, 1), element(2, 4, 0, 9, 1)])
        self.assertEqual((mass, center, inertia), (4, [2, 0, 7], 18))

    def test_shift_preserves_the_world_anchor_and_fixed_angle_external_wrench(self):
        body = {'id': 'slider', 'pose': [1., 2., math.pi/2], 'mass_kg': 1., 'inertia_kg_m2': 1.}
        joint = {'kind': 'prismatic', 'a': 'ground', 'b': 'slider', 'anchor_a_m': [0., 0.],
                 'anchor_b_m': [.1, .2]}
        winner = {'mechanism': {'bodies': [body], 'joints': [joint]},
                  'case': {'loads': [{'body': 'slider', 'wrench_com': [0., 3., 1.]}]}}
        updated, _ = reframe(winner, {'slider': [element(2, 1.2, 2.3, 0, 1)]})
        moved = updated['mechanism']
        before = _anchor(body, joint['anchor_b_m'])
        after = _anchor(moved['bodies'][0], moved['joints'][0]['anchor_b_m'])
        for original, revised in zip(before, after):
            self.assertAlmostEqual(original, revised)
        self.assertAlmostEqual(updated['case']['loads'][0]['wrench_com'][2], .4)
        self.assertEqual(winner['mechanism']['bodies'][0]['pose'], [1., 2., math.pi/2])
