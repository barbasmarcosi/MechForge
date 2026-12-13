"""E044 (E019): external dynamics of the CAD-derived assembly in Chrono, and tooth clearance with a rejected case.

Usage (repo root, cad interpreter, MECHFORGE_PYTHON_CAD and MECHFORGE_ENV_ROOT set):
  PYTHONPATH=. python evidence/e044-cad-dynamics/run_e044.py RUN_DIR > RUN_DIR/summary.json
"""
import json
import sys
from pathlib import Path

from mechforge.assembly_examples import request
from mechforge.chrono_examples import forward_request, prescribed_request, with_policy
from mechforge.run import execute

ROOT = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=False)
graph = json.loads((ROOT / 'evidence/e036-cad-mass-feedback/cad/result.json').read_text())['winner']['mechanism']
spec = request(); cases = {c['id']: c for c in spec['compiler']['cases']}; motor = spec['motor']
summary = {'chrono': {}}
runs = {
    'prescribed_nominal_60rpm': prescribed_request({**graph, 'loads': cases['nominal']['loads']}, rpm=cases['nominal']['rpm'], samples=360),
    'prescribed_loaded_90rpm': prescribed_request({**graph, 'loads': cases['loaded']['loads']}, rpm=cases['loaded']['rpm'], samples=360),
}
bodies = [{**b, 'inertia_kg_m2': b['inertia_kg_m2'] + (motor['rotor_inertia_kg_m2'] if b['id'] == graph['driver_body'] else 0.)} for b in graph['bodies']]
runs['forward_loaded_motor'] = with_policy(forward_request({**graph, 'bodies': bodies, 'loads': cases['loaded']['loads']}, dt=5e-4, steps=100, torque=1.0, damping=.005, omega=2.))
for name, s in runs.items():
    try:
        man = execute({'schema_version': 1, 'task': 'chrono_dynamics', 'spec': s}, out / name)
        r = json.loads((out / name / 'result.json').read_text())['summary']
        summary['chrono'][name] = {'status': man['status'], 'max_errors': r.get('max_errors'), 'tolerances': r.get('tolerances'),
                                   'failed_metrics': r.get('failed_metrics'), 'substep_policy': r.get('substep_policy'), 'excluded_from_gate': r.get('excluded_from_gate')}
    except Exception as exc:
        summary['chrono'][name] = {'status': 'error', 'error': '%s: %s' % (type(exc).__name__, exc)}
gear = json.loads((ROOT / 'evidence/e028-transmission/run2/2_gears/request.json').read_text())['spec']
try:
    man = execute({'schema_version': 1, 'task': 'gear_cad', 'spec': {**gear, 'center_delta_m': 8e-5}}, out / 'gear_cad_delta80um')
    r = json.loads((out / 'gear_cad_delta80um/result.json').read_text())
    summary['gear_cad'] = {'status': man['status'], 'failed_checks': r['summary']['failed_checks'],
                           'sweeps': [{k: s.get(k) for k in ('case', 'center_distance_m', 'expected_flank_gap_mm', 'common_volume_max_mm3', 'min_distance_range_mm')} for s in r['mesh']['sweeps']]}
    sweep = json.loads((ROOT / 'evidence/e028-transmission/run2/5_clearance/request.json').read_text())['spec']
    rel = str((out / 'gear_cad_delta80um').resolve().relative_to(ROOT))
    man = execute({'schema_version': 1, 'task': 'collision_sweep', 'spec': {**sweep, 'gear_runs': [rel]}}, out / 'clearance_delta80um')
    r = json.loads((out / 'clearance_delta80um/result.json').read_text())
    summary['clearance'] = {'status': man['status'], 'summary': r['summary'],
                            'pairs': [{'id': p['id'], 'reference': p['reference'], 'sweep_status': p['sweep']['status'],
                                       'certified_lower_bound_m': p['sweep']['certified_lower_bound_m'], 'min_mesh_distance_m': p['sweep']['min_mesh_distance_m']} for p in r['pairs']]}
except Exception as exc:
    summary['clearance_error'] = '%s: %s' % (type(exc).__name__, exc)
print(json.dumps(summary, indent=1, default=str))
