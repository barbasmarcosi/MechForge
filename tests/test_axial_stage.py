import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from mechforge.axial_stage import _support, build

ROOT = Path(__file__).parents[1]
RUN = ROOT/'evidence/e028-transmission/run2'
EVIDENCE = ROOT/'evidence/e053-layout'


class AxialStageTests(unittest.TestCase):
    def test_offset_reaction_ratio_and_invalid_station(self):
        stage = json.loads((RUN/'1_stage/result.json').read_bytes())
        for side, offset, ratio in [('driver', -.003, 2/3), ('driven', .003, 1.5)]:
            a, b = _support(stage, side, offset)['result']['support_loads_n']
            self.assertAlmostEqual(a/b, ratio)
        with self.assertRaises(ValueError):
            _support(stage, 'driver', .015)

    @unittest.skipUnless(importlib.util.find_spec('cadquery'), 'optional CAD required')
    def test_layout_clash_and_step_exchange(self):
        spec = json.loads((ROOT/'examples/axial-stage.json').read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            bad, good = build(RUN, spec, Path(tmp)/'stage')['layouts']
            self.assertCountEqual(bad['failures'], ['overlap:driver_lower/driven_lower',
                                                    'overlap:driver_upper/driven_upper'])
            self.assertEqual(good['failures'], [])
            self.assertEqual(len(good['common_volume_mm3']), 28)
            self.assertEqual(good['roundtrip']['restored_solids'], 60)
            self.assertEqual(len(good['bom']), 8)

    def test_committed_report_matches_its_artifacts(self):
        report = json.loads((EVIDENCE/'layout.json').read_bytes())
        rejected, accepted = report['layouts']
        self.assertEqual(sorted(rejected['failures']),
                         ['overlap:driver_lower/driven_lower', 'overlap:driver_upper/driven_upper'])
        self.assertEqual(accepted['failures'], [])
        for row in report['layouts']:
            with self.subTest(file=row['file']):
                self.assertEqual(hashlib.sha256((EVIDENCE/row['file']).read_bytes()).hexdigest(), row['sha256'])
        for name, expected in report['source_sha256'].items():
            with self.subTest(source=name):
                self.assertEqual(hashlib.sha256((ROOT/'mechforge'/name).read_bytes().replace(b'\r\n', b'\n')).hexdigest(),
                                 expected)
