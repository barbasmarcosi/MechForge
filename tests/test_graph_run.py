import json
import tempfile
import unittest
from pathlib import Path
from mechforge.planar_examples import geared_yoke
from mechforge.graph_search_examples import requirements
from mechforge.run import execute,verify


class GraphRunTests(unittest.TestCase):
    def test_graph_run(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'graph'; req={'schema_version':1,'task':'planar_graph','spec':{'mechanism':geared_yoke(),'rpm':60,'samples':72}}
            m=execute(req,out)
            self.assertEqual(m['status'],'graph_solved'); self.assertIn('planar.py',m['source_sha256']); self.assertTrue(verify(out)['valid'])
            self.assertEqual(len(json.loads((out/'result.json').read_text())['rows']),73)
    def test_search_run(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'search'; req={'schema_version':1,'task':'graph_search','spec':requirements(True)}
            m=execute(req,out)
            self.assertEqual(m['status'],'candidate_found'); self.assertIn('graph_search.py',m['source_sha256']); self.assertTrue(verify(out)['valid'])
            self.assertEqual(json.loads((out/'result.json').read_text())['winner']['template'],'geared')
            req['spec']['cases'][1]['limits']['peak_torque_nm']['max']=.4; out=Path(folder)/'no-candidate'
            self.assertEqual(execute(req,out)['status'],'no_candidate'); self.assertTrue(verify(out)['valid'])
