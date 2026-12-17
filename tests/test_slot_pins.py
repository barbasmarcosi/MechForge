import importlib.util
import unittest

from mechforge.slot_pins import _half_extents


class SlotPins(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'CadQuery unavailable')
    def test_measures_internal_faces_of_through_slot(self):
        import cadquery as cq

        block = cq.Workplane('XY').box(24., 35., 4.)
        slot = block.faces('>Z').workplane().rect(3., 25.).cutThruAll().val()
        side, end = _half_extents(slot)
        self.assertAlmostEqual(side, .0015)
        self.assertAlmostEqual(end, .0125)
        with self.assertRaisesRegex(RuntimeError, 'internal slot faces'):
            _half_extents(block.val())
