import importlib.util
import unittest

from mechforge.assembly_clearance import _loaded_pair, validate_config
from mechforge.joint_pins import _measured_radius


class AssemblyClearance(unittest.TestCase):
    def test_axial_placements_and_external_envelopes_must_match(self):
        with self.assertRaisesRegex(ValueError, 'same bodies'):
            validate_config({'other_body_z_m': {'rod': .03}, 'other_body_deviation_upper_m': {},
                             'deviation_source': 'test', 'min_gap_m': .001})

    def test_pin_config_requires_unique_moving_joints(self):
        pin = {'a': 'crank', 'b': 'rod', 'pin_radius_m': .002, 'bore_radius_m': .00205,
               'boss_radius_m': .003, 'end_projection_m': 0., 'pin_tolerance_m': 0.,
               'bore_tolerance_m': 0., 'alignment_upper_m': 0., 'min_radial_gap_m': 1e-5,
               'deviation_upper_m': 0., 'source': 'fixture'}
        config = {'other_body_z_m': {}, 'other_body_deviation_upper_m': {},
                  'min_gap_m': .001, 'deviation_source': 'fixture', 'pin_joints': [pin]}
        validate_config(config)
        reversed_pin = {**pin, 'a': 'rod', 'b': 'crank'}
        with self.assertRaisesRegex(ValueError, 'unique pairs'):
            validate_config({**config, 'pin_joints': [pin, reversed_pin]})

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_deviation_can_make_a_nominally_clear_pair_unresolved(self):
        import cadquery as cq

        box = cq.Workplane('XY').box(2, 2, 2).val()
        separated = box.translate((4, 0, 0))
        a = ({'part': 'a', 'deviation_upper_m': .0011}, box, box)
        b = ({'part': 'b', 'deviation_upper_m': .0001}, separated, separated)
        row = _loaded_pair(a, b, .001)
        self.assertGreater(row['continuous_distance_lower_bound_m'], .001)
        self.assertAlmostEqual(row['loaded_distance_lower_bound_m'], .00079999)
        self.assertEqual(row['status'], 'verification_pending')
        b = (b[0], box.translate((1, 0, 0)), separated)
        row = _loaded_pair(a, b, .001)
        self.assertEqual(row['status'], 'failed')
        self.assertAlmostEqual(row['initial_overlap_mm3'], 4.)

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_containment_is_a_measured_collision(self):
        import cadquery as cq

        outer = cq.Workplane('XY').box(6, 6, 6).val()
        inner = cq.Workplane('XY').box(2, 2, 2).val()
        row = _loaded_pair(({'part': 'a', 'deviation_upper_m': 0}, outer, outer),
                           ({'part': 'b', 'deviation_upper_m': 0}, inner, inner), .001)
        self.assertEqual(row['status'], 'failed')
        self.assertAlmostEqual(row['initial_overlap_mm3'], 8.)

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_later_cut_cannot_leave_a_partial_wall_accepted_as_a_bore(self):
        import cadquery as cq

        sleeve = cq.Workplane('XY').circle(5).circle(2).extrude(4).val()
        self.assertAlmostEqual(_measured_radius(sleeve, (0., 0.), .002), .002)
        crossing = cq.Solid.makeCylinder(1, 4, cq.Vector(2, 0, 0))
        with self.assertRaisesRegex(RuntimeError, 'Complete coaxial'):
            _measured_radius(sleeve.cut(crossing), (0., 0.), .002)
