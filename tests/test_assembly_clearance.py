import importlib.util
import unittest

from mechforge.assembly_clearance import _loaded_pair, validate_config


class AssemblyClearance(unittest.TestCase):
    def test_axial_placements_and_external_envelopes_must_match(self):
        with self.assertRaisesRegex(ValueError, 'same bodies'):
            validate_config({'other_body_z_m': {'rod': .03}, 'other_body_deviation_upper_m': {},
                             'deviation_source': 'test', 'min_gap_m': .001})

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
