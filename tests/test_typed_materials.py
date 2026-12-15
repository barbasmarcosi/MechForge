import json
from pathlib import Path
import unittest

from mechforge import ir, synthesis
from mechforge.link_fem import _select


class TypedMaterials(unittest.TestCase):
    def test_synthesis_retains_distinct_link_and_converter_density(self):
        request = Path(__file__).resolve().parents[1] / 'examples/machine-material-branches.json'
        spec = {'schema_version': 1, **json.loads(request.read_bytes())['spec']['design']}
        result = synthesis.build(spec, None, max_finalists=1)
        winner = result['winner']
        graph = {body['id']: body for body in winner['mechanism']['bodies']}
        rod, slider = graph['rod_a'], graph['a']
        self.assertEqual(rod['material'], spec['component_materials']['rod'])
        self.assertEqual(slider['material'], spec['component_materials']['slider'])
        self.assertAlmostEqual(rod['mass_kg'], 1200 * .012 * .003 * .08)
        self.assertAlmostEqual(slider['mass_kg'], 1800 * .024 * .035 * .004)
        self.assertNotIn('material', graph['motor'])

    def test_identical_ids_cannot_define_conflicting_materials(self):
        declaration = {'id': 'fixture', 'source': 'test declaration', 'density_kg_m3': 1000}
        req = {'outputs': [{'id': 'shaft', 'kind': 'rotary_output'}]}
        design = synthesis.assemble(req, [[-2]], {'stage_spacing_m': .05})
        for component, density in zip(design['components'][:2], (1000, 2000)):
            component['material'] = {**declaration, 'density_kg_m3': density}
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            ir.check(design)

    def test_structural_gate_requires_the_dynamic_material_identity(self):
        record = {'id': 'verified', 'source': 'test declaration', 'density_kg_m3': 1200}
        request = {'family': 'typed_planar', 'design': {'material': {'density_kg_m3': 2700}}}
        body = {'id': 'link', 'material': record}
        winner = {'mechanism': {'bodies': [body]},
                  'design': {'components': [{**body, 'kind': 'rod'}]}}
        cases = b'{"cases": [{"status": "verified"}]}'
        spec = {'body': 'link', 'case_index': 0, 'material': {'label': 'different', 'density_kg_m3': 1200}}
        with self.assertRaisesRegex(ValueError, 'material identity'):
            _select(lambda _: cases, {'winner': winner}, request, spec)
