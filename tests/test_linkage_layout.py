"""Axial stack arithmetic and CAD clearance of the compiled linkage beside a stage."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from mechforge.linkage_layout import bands, build, envelope, inside, stack

ROOT = Path(__file__).parents[1]
RUN = ROOT/'evidence/e028-transmission/run2'


class StackArithmetic(unittest.TestCase):
    def test_bands_envelope_and_stack_order(self):
        rows = bands(0.03, 0.003, 0.004, 0.005)
        self.assertEqual([(n, round(a, 6), round(b, 6)) for n, a, b in rows],
                         [('gear', -0.002, 0.002), ('lower_bearing', -0.0145, -0.0095),
                          ('upper_bearing', 0.0155, 0.0205)])
        # Shaft ends 3 mm past each bearing outer face; every kept span clears 2 x 0.0005 mm.
        spans = envelope(rows, 0.0005, -0.017, 0.023)
        self.assertEqual([(round(a, 6), round(b, 6)) for a, b in spans],
                         [(-0.0165, -0.015), (-0.009, -0.0025), (0.0025, 0.015), (0.021, 0.0225)])
        geometry = {'crank': 0.003, 'rod': 0.003, 'slider': 0.004}
        items, low, high, overlaps = stack({'crank': 0.0028, 'rod': 0.0064, 'slider': 0.01}, geometry)
        self.assertEqual([(i[0], round(i[1], 6), round(i[2], 6)) for i in items],
                         [('crank', 0.0028, 0.0058), ('rod', 0.0064, 0.0094), ('slider', 0.01, 0.014)])
        self.assertEqual((round(low, 6), round(high, 6), overlaps), (0.0028, 0.014, []))
        self.assertTrue(inside(items, spans))
        _, _, _, overlaps = stack({'crank': 0., 'rod': 0., 'slider': 0.}, geometry)
        self.assertEqual(sorted(overlaps), ['crank/rod', 'rod/slider'])
        self.assertEqual(envelope(rows, 0.01, -0.017, 0.023), [])


class LinkageLayoutTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'optional CAD required')
    def test_coplanar_rejected_and_stacked_clears_the_stage(self):
        spec = json.loads((ROOT/'examples/linkage-layout.json').read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            coplanar, stacked = build(RUN, spec, Path(tmp)/'layout')['layouts']
        self.assertTrue(coplanar['failures'])
        self.assertIn('interference:crank/rod', coplanar['failures'])
        self.assertFalse(coplanar['inside_free_span'])
        self.assertEqual(stacked['failures'], [])
        self.assertTrue(stacked['inside_free_span'])
        self.assertEqual(stacked['max_common_volume_mm3'], 0.0)
        self.assertGreaterEqual(stacked['closest']['distance_m'], spec['min_clearance_m'])


if __name__ == '__main__':
    unittest.main()
