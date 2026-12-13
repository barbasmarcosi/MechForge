"""E036: feed CAD gear masses back into the E015 assembly screen and see what changes.

Usage (repo root, cad interpreter): PYTHONPATH=. python evidence/e036-cad-mass-feedback/run_e036.py > evidence/e036-cad-mass-feedback/summary.json
Both runs use the E015 assembly request restricted to the 5 mm bore (the only bore the E028 CAD gears
were built with). 'annulus' is the E015 model; 'cad' replaces each gear's mass and polar inertia with
the CQ Gears values from evidence/e028-transmission/run2/2_gears. Nothing else differs.
"""
import hashlib
import json
from pathlib import Path

from mechforge.assembly_examples import request
from mechforge.run import execute

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
src = ROOT / 'evidence/e028-transmission/run2/2_gears'
res = json.loads((src / 'result.json').read_text()); greq = json.loads((src / 'request.json').read_text())['spec']
sha = hashlib.sha256((src / 'result.json').read_bytes()).hexdigest()
props = [{'teeth': t, 'bore_m': greq['bore_m'], 'module_m': greq['module_m'], 'width_m': greq['width_m'],
          'density_kg_m3': greq['density_kg_m3'], 'mass_kg': g['mass']['mass_kg'], 'polar_inertia_kg_m2': g['mass']['polar_inertia_kg_m2'],
          'source': 'evidence/e028-transmission/run2/2_gears/result.json sha256 ' + sha + ' gear ' + g['name']}
         for t, g in zip(greq['teeth'], res['gears'])]
base = {**request(), 'diameters_m': [.005]}
out = {}
for label, spec in (('annulus', base), ('cad', {**base, 'gear_properties': props})):
    folder = HERE / label
    manifest = execute({'schema_version': 1, 'task': 'assembly_screen', 'spec': spec}, folder)
    r = json.loads((folder / 'result.json').read_text()); c = r['candidates'][0]
    out[label] = {'status': manifest['status'], 'winner': r['winner'] is not None, 'failures': c['failures'],
                  'properties': c['properties'], 'moving_mass_kg': c['operating'].get('moving_mass_kg'),
                  'startup': {k: v for k, v in (c.get('startup') or {}).items() if not isinstance(v, list)},
                  'stage_gear': {k: c['stage']['gear'][k] for k in ('factored_tangential_force_n', 'factored_radial_force_n', 'center_distance_m')} if 'stage' in c else None}
print(json.dumps(out, indent=1, default=str))
