"""E041: compare FMPy runs of the OpenModelica FMUs with the closed form (rotor) and the native solver (pendulum).

Usage (repo root, core interpreter): PYTHONPATH=. python evidence/e041-fmu/compare.py > evidence/e041-fmu/compare.out.json
Tolerances declared before the run, same as E033: rotor omega 1e-6 rad/s; pendulum angle 1e-5 rad, omega 1e-3 rad/s,
motor work 1e-6 J against the native RK4 at dt/10. Gated: model exchange. Co-simulation is reported only.
"""
import json
import math
from pathlib import Path

from mechforge.chrono_examples import cases
from mechforge.forward import simulate

HERE = Path(__file__).resolve().parent
TOL = {'rotor_omega': 1e-6, 'angle': 1e-5, 'omega': 1e-3, 'work': 1e-6}
data = json.loads((HERE / 'fmu_results.json').read_text())['models']
f = cases()['forward_pendulum'][1]['forward']
ref = simulate({**f, 'dt_s': f['dt_s'] / 10, 'steps': f['steps'] * 10})['rows'][::10]


def score(kind):
    rot, pen = data['Rotor'].get(kind, {}), data['Pendulum'].get(kind, {})
    if 'error' in rot or 'error' in pen or not rot or not pen:
        return {'ran': False, 'errors': [x.get('error') for x in (rot, pen)]}
    er = max(abs(w - (4 - 3 * math.exp(-.5 * t))) for t, w in zip(rot['time'], rot['w']))
    ok_grid = len(pen['time']) == len(ref) and all(abs(t - b['time_s']) < 1e-9 for t, b in zip(pen['time'], ref))
    if not ok_grid:
        return {'ran': True, 'rotor_max_omega_error_rad_s': er, 'pendulum_grid_matches_reference': False, 'samples': len(pen['time'])}
    ea = max(abs(a - b['theta_rad']) for a, b in zip(pen['theta'], ref))
    ew = max(abs(a - b['omega_rad_s']) for a, b in zip(pen['w'], ref))
    ek = max(abs(a - b['motor_net_work_j']) for a, b in zip(pen['work'], ref))
    return {'ran': True, 'samples': len(pen['time']), 'rotor_max_omega_error_rad_s': er, 'pendulum_max_angle_error_rad': ea,
            'pendulum_max_omega_error_rad_s': ew, 'pendulum_max_work_error_j': ek,
            'passed': er <= TOL['rotor_omega'] and ea <= TOL['angle'] and ew <= TOL['omega'] and ek <= TOL['work']}


me, cs = score('ModelExchange'), score('CoSimulation')
print(json.dumps({'tolerances': TOL, 'model_exchange_gated': me, 'co_simulation_reported': cs,
                  'status': 'pass' if me.get('passed') else 'fail'}, indent=1))
