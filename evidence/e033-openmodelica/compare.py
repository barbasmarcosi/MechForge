"""E033: compare the OpenModelica results with the closed form (rotor) and the native solver (pendulum).

Usage (repo root, core interpreter): PYTHONPATH=. python evidence/e033-openmodelica/compare.py > evidence/e033-openmodelica/compare.out.json
Tolerances (declared before the run, E017 rule): rotor omega 1e-6 rad/s against the closed form (as in
tests/test_chrono.py); pendulum angle 1e-5 rad, omega 1e-3 rad/s, motor work 1e-6 J against the native
RK4 at dt/10 (the E017 forward reference).
"""
import csv
import json
import math
from pathlib import Path

from mechforge.chrono_examples import cases
from mechforge.forward import simulate

HERE = Path(__file__).resolve().parent


def read(name):
    rows = list(csv.DictReader(open(HERE / name)))
    out, seen = [], set()
    for r in rows:  # keep the first row at each output time (event rows repeat a time)
        t = round(float(r['time']), 12)
        if t not in seen:
            seen.add(t); out.append({k: float(v) for k, v in r.items()})
    return out


rot = read('Rotor_res.csv')
err_rot = max(abs(r['w'] - (4 - 3 * math.exp(-.5 * r['time']))) for r in rot)
f = cases()['forward_pendulum'][1]['forward']
ref = simulate({**f, 'dt_s': f['dt_s'] / 10, 'steps': f['steps'] * 10})['rows'][::10]
pen = read('Pendulum_res.csv')
assert len(pen) == len(ref) == 101, (len(pen), len(ref))
for a, b in zip(pen, ref):
    assert abs(a['time'] - b['time_s']) < 1e-12
ea = max(abs(a['theta'] - b['theta_rad']) for a, b in zip(pen, ref))
ew = max(abs(a['w'] - b['omega_rad_s']) for a, b in zip(pen, ref))
ewk = max(abs(a['work'] - b['motor_net_work_j']) for a, b in zip(pen, ref))
out = {'rotor': {'samples': len(rot), 'max_omega_error_vs_closed_form_rad_s': err_rot, 'tolerance': 1e-6, 'passed': err_rot <= 1e-6},
       'pendulum': {'samples': len(pen), 'max_angle_error_rad': ea, 'max_omega_error_rad_s': ew, 'max_work_error_j': ewk,
                    'tolerances': {'angle_rad': 1e-5, 'omega_rad_s': 1e-3, 'work_j': 1e-6},
                    'passed': ea <= 1e-5 and ew <= 1e-3 and ewk <= 1e-6}}
print(json.dumps(out, indent=1))
