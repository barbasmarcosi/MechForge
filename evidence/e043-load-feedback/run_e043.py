"""E043: CAD gears for four bores, then load feedback from the CAD-mass assembly into the shaft screen.

Usage (repo root, cad interpreter, MECHFORGE_PYTHON_CAD set):
  PYTHONPATH=. python evidence/e043-load-feedback/run_e043.py RUN_DIR > RUN_DIR/summary.json
"""
import hashlib
import json
import sys
from pathlib import Path

from mechforge.assembly_examples import request
from mechforge.run import execute

ROOT = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=False)
BORES = [.004, .005, .0055, .006]
gear_spec = json.loads((ROOT / 'evidence/e028-transmission/run2/2_gears/request.json').read_text())['spec']
props = []; cad = {}
for d in BORES:
    folder = out / ('gear_cad_%gmm' % (d * 1000))
    try:
        man = execute({'schema_version': 1, 'task': 'gear_cad', 'spec': {**gear_spec, 'bore_m': d}}, folder)
    except Exception as exc:  # recorded, never hidden
        cad[d] = {'status': 'error', 'error': '%s: %s' % (type(exc).__name__, exc)}; continue
    res = json.loads((folder / 'result.json').read_text()); sha = hashlib.sha256((folder / 'result.json').read_bytes()).hexdigest()
    cad[d] = {'status': man['status'], 'masses_kg': [g['mass']['mass_kg'] for g in res['gears']], 'valid': [g['valid_solid'] for g in res['gears']]}
    if man['status'] != 'checks_passed':
        continue
    for t, g in zip(gear_spec['teeth'], res['gears']):
        props.append({'teeth': t, 'bore_m': d, 'module_m': gear_spec['module_m'], 'width_m': gear_spec['width_m'],
                      'density_kg_m3': gear_spec['density_kg_m3'], 'mass_kg': g['mass']['mass_kg'],
                      'polar_inertia_kg_m2': g['mass']['polar_inertia_kg_m2'],
                      'source': '%s/result.json sha256 %s gear %s' % (folder.name, sha, g['name'])})
spec = {**request(), 'diameters_m': BORES, 'gear_properties': props, 'max_equilibrium_residual': 1e-9}
man = execute({'schema_version': 1, 'task': 'load_feedback', 'spec': spec}, out / 'feedback')
r = json.loads((out / 'feedback/result.json').read_text())
rows = []
for c in r['candidates']:
    row = {'bore_m': c['bore_m'], 'failures': c['failures']}
    if 'screen' in c:
        row['screen'] = {'failures': c['screen']['failures'], 'factored_mesh_force_n': c['screen']['factored_mesh_force_n'],
                         'shafts': {s['side']: {'von_mises_mpa': s['peak_von_mises_pa'] / 1e6, 'deflection_um': s['peak_deflection_m'] * 1e6} for s in c['screen']['shafts']}}
        row['equilibrium'] = c['equilibrium']
        row['feedback'] = {s['side']: {'factored_peak_load_n': s['factored_peak_load_n'], 'steady_only_n': s['steady_only'], 'startup_only_n': s['startup_only'],
                                       'factored_peak_torque_nm': s['factored_peak_torque_nm'],
                                       'envelope_von_mises_mpa': s['envelope']['peak_von_mises_pa'] / 1e6, 'envelope_deflection_um': s['envelope']['peak_deflection_m'] * 1e6,
                                       'per_sample_von_mises_mpa': s['per_sample_max']['peak_von_mises_pa'] / 1e6, 'per_sample_deflection_um': s['per_sample_max']['peak_deflection_m'] * 1e6,
                                       'failures': s['failures']} for s in c['feedback_shafts']}
    else:
        row['error'] = c.get('error')
    rows.append(row)
print(json.dumps({'gear_cad': {str(k): v for k, v in cad.items()}, 'feedback_status': man['status'], 'summary': r['summary'], 'candidates': rows}, indent=1))
