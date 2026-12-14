"""Structural source provenance and conservative volume integration."""
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

import numpy as np

from mechforge.link_fem import _input, _section_reference, _source
from mechforge.workers.fem_solid import TET_EDGES, add_affine_body_load

ROOT = Path(__file__).parents[1]
SPEC = json.loads((ROOT / 'examples/typed-rod-fem.json').read_bytes())['spec']


class LinkFem(unittest.TestCase):
    def test_affine_body_load_reproduces_force_and_moment(self):
        corners = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [0., 0., 1.]])
        coords = dict(enumerate([*corners, *[(corners[a] + corners[b])/2 for a, b in TET_EDGES]], 1))
        field = {'origin_n_m3': [0., 2., 0.], 'gradient_n_m4': [[0., 0., 0.], [3., 0., 0.], [0., 0., 0.]]}
        loads = {}
        volume = add_affine_body_load([(1, list(coords))], coords, field, loads, 1e-12)
        self.assertAlmostEqual(volume, 1 / 6)
        np.testing.assert_allclose(sum(np.array(f) for f in loads.values()), [0., 11/24, 0.], atol=1e-15)
        moments = sum(np.cross(coords[n], f) for n, f in loads.items())
        np.testing.assert_allclose(moments, [-13/120, 0., 2/15], atol=1e-15)
        coords[5] = coords[5] + [.01, 0., 0.]
        with self.assertRaisesRegex(ValueError, 'straight-sided'):
            add_affine_body_load([(1, list(coords))], coords, field, {}, 1e-12)

    def test_centered_axial_pair_gives_uniform_tension(self):
        ref = _section_reference((2., 3., 4.), [0., 0.], [[0., 0.], [0., 0.]], [-24., 0.])
        self.assertEqual(ref['midsection_axial_force_n'], 24.)
        self.assertEqual(ref['nominal_edge_stress_pa'], [2., 2.])

    def test_source_selects_a_balanced_worst_sample_and_rejects_wrong_hash(self):
        with ZipFile(_input(SPEC)) as archive:
            source, _ = _source(archive, SPEC)
            self.assertEqual(source['samples_screened'], 145)
            self.assertEqual(source['selected']['sample_index'], 113)
            self.assertEqual(source['step_path'], 'cad/part-007.step')
            with self.assertRaisesRegex(ValueError, 'density'):
                _source(archive, {**SPEC, 'material': {**SPEC['material'], 'density_kg_m3': 1.}})
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            _input({**SPEC, 'archive_sha256': '0' * 64})
