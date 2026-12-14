"""E058: the placed shaft, drawn and measured back; no CAD kernel beyond ezdxf."""
import json
from pathlib import Path
import unittest

from mechforge.shaft_drawing import params, verify

ROOT = Path(__file__).parents[1]
EVIDENCE = ROOT / 'evidence/e058-shaft-drawing'


class ShaftGeometry(unittest.TestCase):
    def test_geometry_comes_from_the_accepted_layout(self):
        p = params()
        self.assertEqual(p['diameter_mm'], 5.0)
        self.assertAlmostEqual(p['length_mm'], 39.0, places=9)
        self.assertEqual(p['origin_mm'], 3.0)
        self.assertEqual(p['bearing_centres_mm'], [-12.0, 18.0])
        self.assertEqual(p['bearing_width_mm'], 5.0)
        self.assertEqual(p['gear_width_mm'], 4.0)
        self.assertEqual(sorted(round(x, 9) for x in [-14.5, -9.5, -2.0, 2.0, 15.5, 20.5]),
                         sorted(round(x, 9) for x in [-p['gear_width_mm'] / 2, p['gear_width_mm'] / 2]
                                + [c - p['bearing_width_mm'] / 2 for c in p['bearing_centres_mm']]
                                + [c + p['bearing_width_mm'] / 2 for c in p['bearing_centres_mm']]))

    def test_committed_drawing_meets_its_declared_checks(self):
        committed = json.loads((EVIDENCE / 'verify.json').read_text())
        self.assertTrue(committed['valid'])
        for got, want in zip(committed['expected_bbox_mm'], [-16.5, -2.5, 22.5, 2.5]):
            self.assertAlmostEqual(got, want, places=9)
        self.assertEqual(committed['expected_seat_lines'], 6)
        self.assertEqual([round(v, 9) for v in committed['expected_dimensions_mm']],
                         [2.0, 5.0, 5.0, 18.0, 30.0, 39.0])
        # The committed drawing must still verify against the current module and layout.
        made = json.loads((EVIDENCE / 'make.json').read_text())
        self.assertEqual(made['side'], 'driven')
        fresh = verify(EVIDENCE)
        self.assertTrue(fresh['valid'])
        self.assertEqual(fresh['expected_dimensions_mm'], committed['expected_dimensions_mm'])


if __name__ == '__main__':
    unittest.main()
