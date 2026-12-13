import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from mechforge.run import execute,verify

class RunTests(unittest.TestCase):
    def spec(self,name):
        return json.loads((Path(__file__).parents[1]/'examples'/name).read_text())
    def test_manifest_and_tamper(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run'; req={'schema_version':1,'task':'linear_reciprocation','spec':self.spec('reciprocation.json')}
            manifest=execute(req,out)
            self.assertEqual(manifest['status'],'candidate_found')
            self.assertTrue(verify(out)['valid'])
            with self.assertRaises(FileExistsError): execute(req,out)
            (out/'result.json').write_text('{}')
            self.assertEqual(verify(out)['modified'],['result.json'])
    def test_no_candidate_and_invalid(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run'; spec=self.spec('reciprocation.json'); spec['limits']['peak_torque_nm']=0.001
            req={'schema_version':1,'task':'linear_reciprocation','spec':spec}
            self.assertEqual(execute(req,out)['status'],'no_candidate')
            bad=Path(folder)/'bad'
            with self.assertRaises(ValueError): execute({**req,'task':'unknown'},bad)
            self.assertFalse(bad.exists())
    @unittest.skipUnless(all(importlib.util.find_spec(x) for x in ('cadquery','numpy')), 'optional CAD/dynamics dependencies unavailable')
    def test_integrated_artifact(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run'; spec=self.spec('pipeline.json')
            spec['kinematics'].update(crank_options_mm=[30],coupler_options_mm=[100],rocker_options_mm=[65])
            req={'schema_version':1,'task':'fourbar_integrated','spec':spec}
            manifest=execute(req,out)
            self.assertIn('cad/assembly.step',manifest['artifacts_sha256'])
            self.assertTrue(verify(out)['valid'])
            (out/'cad/assembly.step').unlink()
            self.assertEqual(verify(out)['missing'],['cad/assembly.step'])
