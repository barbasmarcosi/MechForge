"""E037: solid FEM of the E028 driven shaft under the gear load of the assembly (E020 exit step).

Usage (repo root, cad interpreter, MECHFORGE_ENV_ROOT set):
  PYTHONPATH=. python evidence/e037-shaft-fem/run_e037.py > evidence/e037-shaft-fem/summary.json

Load case taken from evidence/e028-transmission/run2/1_stage (winner): factored mesh force, the
vector sum of the tangential and radial components, at the gear at mid-span of the 30 mm bearing
span; shaft diameter 5 mm; E and nu as in the E028 requirements (assumed constants). The two
bearings are ideal simple supports at the span ends. Only bending is solved here; the shaft
torque is not applied (torsion was checked in E019).

Declared before the first run (same values as E019): deflection and bending stress at x = L/4
within 2 % of the Timoshenko beam closed form, equilibrium to 1e-6 of the load, less than 0.5 %
change between the two finest meshes. The deflection under the load is reported, not gated,
because the load is spread over one cross-section there. The E028 shaft screen (Euler-Bernoulli,
mechforge/shaft.py) is reported next to the FEM; its error is not gated.
"""
import hashlib
import json
import math
from pathlib import Path

from mechforge.run import execute
from mechforge.shaft import evaluate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
src = ROOT / 'evidence/e028-transmission/run2'
stage = json.loads((src / '1_stage/result.json').read_text())
sha = hashlib.sha256((src / '1_stage/result.json').read_bytes()).hexdigest()
reqs = json.loads((src / 'requirements.json').read_text())
w = stage['winner']; g = w['gear']; shaft = next(s for s in w['shafts'] if s['side'] == 'driven')
P = math.hypot(g['factored_tangential_force_n'], g['factored_radial_force_n'])
L = reqs['shaft']['driven']['span_m']; d = w['bore_m']
mat = {'young_pa': reqs['shaft']['driven']['young_pa'], 'poisson': reqs['poisson']}
case = {'id': 'e028_driven_shaft', 'section': 'circle', 'length_m': L, 'diameter_m': d,
        'analysis': 'simply_supported_point_load', 'force_n': P, 'load_x_m': L / 2, 'measure_x_m': L / 4,
        'report_only': ['load_point_deflection_m']}
request = {'schema_version': 1, 'task': 'fem_solid', 'spec': {
    'material': mat, 'cases': [case], 'mesh_divisions': [3, 4, 6],
    'tolerances': {'displacement_rel': .02, 'stress_rel': .02, 'equilibrium_rel': 1e-6, 'convergence_rel': .005},
    'timeout_s': 1800}}

if __name__ == '__main__':
    folder = HERE / 'run'
    manifest = execute(request, folder)
    r = json.loads((folder / 'result.json').read_text()); c = r['cases'][0]
    # the shaft screen as E028 ran it, on the same single load (no torques given here, so only bending)
    screen = evaluate({'span_m': L, 'young_pa': mat['young_pa'], 'rpm': 180., 'life_hours': 1e4, 'samples': 100,
                       'radial_loads': [{'x_m': L / 2, 'force_n': [g['factored_tangential_force_n'], g['factored_radial_force_n']]}],
                       'torques': [{'x_m': 0., 'torque_nm': 0.}, {'x_m': L, 'torque_nm': 0.}]}, d)
    fine = [l for l in c['levels'] if l['status'] == 'solved'][-1]['quantities'] if c['levels'] else {}
    out = {'source': 'evidence/e028-transmission/run2/1_stage/result.json sha256 ' + sha,
           'load_n': P, 'span_m': L, 'diameter_m': d, 'material': mat,
           'status': manifest['status'], 'failed_checks': r['summary']['failed_checks'],
           'comparisons': c.get('comparisons'),
           'e028_shaft_screen': {'peak_deflection_m': screen['peak_deflection_m'], 'peak_bending_nm': screen['peak_bending_nm'],
                                 'support_loads_n': screen['support_loads_n'],
                                 'e028_recorded_peak_deflection_m': shaft['peak_deflection_m']},
           'fem_load_point_deflection_m': fine.get('load_point_deflection_m'),
           'screen_vs_fem_load_point_deflection_rel': (abs(screen['peak_deflection_m']) - abs(fine['load_point_deflection_m'])) / abs(fine['load_point_deflection_m'])
           if fine.get('load_point_deflection_m') else None}
    print(json.dumps(out, indent=1))
