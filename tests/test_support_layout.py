import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

from mechforge.machine import _support_layout
from mechforge.support_layout import _pair, validate_config


class SupportLayout(unittest.TestCase):
    def test_requires_multiple_group_offsets(self):
        with self.assertRaisesRegex(ValueError, 'at least two'):
            validate_config({'offsets_z_m': {'motor': 0.}, 'min_gap_m': .001})

    def test_required_layout_cannot_skip_support_verification(self):
        with patch('mechforge.support_layout.analyze') as layout:
            stage = _support_layout(Path('.'), {}, {}, [{'status': 'failed'}])
        self.assertEqual(stage['status'], 'verification_pending')
        layout.assert_not_called()

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_initial_clearance_does_not_accept_an_intersecting_envelope(self):
        import cadquery as cq

        block = cq.Workplane('XY').box(2., 2., 2.).val()
        approaching = ({'part': 'moving'}, block.translate((-3., 0., 0.)),
                       cq.Workplane('XY').box(8., 2., 2.).val())
        fixed = block.translate((3., 0., 0.))
        row = _pair(approaching, ({'part': 'fixed'}, fixed, fixed), .001)
        self.assertEqual(row['status'], 'verification_pending')
        self.assertAlmostEqual(row['initial_distance_m'], .004)
        self.assertEqual(row['continuous_distance_lower_bound_m'], 0.)
