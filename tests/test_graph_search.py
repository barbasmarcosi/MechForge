import unittest
from mechforge.graph_search import instantiate,search
from mechforge.graph_search_examples import requirements


class GraphSearchTests(unittest.TestCase):
    def test_affine_and_invalid_expression(self):
        self.assertEqual(instantiate({'a':[{'$param':'x','scale':2,'offset':1}]},{'x':3}),{'a':[7]})
        with self.assertRaises(ValueError): instantiate({'$param':'x','code':'bad'},{'x':3})
    def test_architecture_change_and_refinement(self):
        a=search(requirements(False)); b=search(requirements(True))
        self.assertEqual(a['winner']['template'],'direct')
        self.assertEqual(b['winner']['template'],'geared')
        self.assertEqual(b['winner']['parameters'],{'radius_m':.02})
        self.assertEqual(len(b['candidates']),6)
        self.assertEqual(len(b['winner']['cases']),2)
        self.assertEqual(b['winner']['cases'][0]['summary']['samples'],144)
    def test_robust_case_rejection(self):
        s=requirements(True); s['cases'][1]['limits']['peak_torque_nm']['max']=.4
        r=search(s); self.assertIsNone(r['winner'])
        self.assertTrue(any('loaded:peak_torque_nm' in x['failures'] for x in r['candidates']))
