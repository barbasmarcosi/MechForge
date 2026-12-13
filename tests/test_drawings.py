import tempfile
import unittest
from pathlib import Path

try:
    import cadquery  # noqa: F401
    import ezdxf  # noqa: F401
    HAVE = True
except ImportError:
    HAVE = False


@unittest.skipUnless(HAVE, 'cad profile not installed')
class DrawingsTest(unittest.TestCase):
    def test_gear_drawings_measure_back(self):
        from mechforge.drawings import make, verify
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'dwg'; make(out); r = verify(out)
            self.assertEqual(r['status'], 'checks_passed', r['failed_checks'])
            self.assertEqual(sorted(p.name for p in out.glob('*.dxf')),
                             ['driven_z18_drawing.dxf', 'driven_z18_profile.dxf', 'driver_z36_drawing.dxf', 'driver_z36_profile.dxf'])

    def test_loop_chaining_detects_open_profile(self):
        import ezdxf
        from mechforge.drawings import _loops
        doc = ezdxf.new(); msp = doc.modelspace()
        msp.add_line((0, 0), (1, 0)); msp.add_line((1, 0), (1, 1))
        loops, open_count = _loops(list(msp), 1e-4)
        self.assertEqual(loops, []); self.assertGreater(open_count, 0)


if __name__ == '__main__':
    unittest.main()
