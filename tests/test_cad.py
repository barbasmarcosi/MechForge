import importlib.util, tempfile, unittest
from pathlib import Path
from mechforge.fourbar import Design
from mechforge.cad import export

@unittest.skipUnless(importlib.util.find_spec('cadquery'), 'optional CadQuery dependency unavailable')
class CADTests(unittest.TestCase):
    def test_step_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            for theta in (0,90,180,270):
                result=export(Design(100,25,110,55),Path(tmp)/str(theta),theta)
                self.assertEqual(result['assembly_solids'],4)
                for name,length in [('ground',100),('crank',25),('coupler',110),('rocker',55)]:
                    self.assertAlmostEqual(result['links'][name]['center_distance_mm'],length)
    def test_invalid_hole(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError): export(Design(100,25,110,55),tmp,hole=16)
