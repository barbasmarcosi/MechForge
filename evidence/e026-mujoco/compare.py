"""Run the MuJoCo probe on E017 forward cases and compare with the native solver at dt/10.

Usage (repo root, core interpreter): python evidence/e026-mujoco/compare.py MUJOCO_PYTHON > compare.out.json
Tolerances are the E017 Chrono ones, fixed before this run: angle 1e-5 rad, omega 1e-3 rad/s,
position 1e-6 m, constraint violation 1e-9 m.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from mechforge.chrono_examples import cases
from mechforge.forward import simulate

TOL = {'angle_rad': 1e-5, 'omega_rad_s': 1e-3, 'position_m': 1e-6, 'constraint_violation_m': 1e-9}
HERE = Path(__file__).resolve().parent


def run(py, req):
    p = subprocess.run([py, '-I', str(HERE / 'mujoco_planar.py')], input=json.dumps(req), capture_output=True, text=True, timeout=600)
    if p.returncode:
        raise RuntimeError(p.stderr[-2000:])
    return json.loads(p.stdout)


def main(py):
    out = {'tolerances': TOL, 'cases': []}
    all_cases = cases()
    for cid in ('forward_pendulum', 'forward_fourbar'):
        f = all_cases[cid][1]['forward']
        ref = simulate({**f, 'dt_s': f['dt_s'] / 10, 'steps': f['steps'] * 10})['rows'][::10]
        mech = f['mechanism']; v0 = ref[0]['v']; qvel = []
        for k, b in enumerate(mech['bodies']):
            t0 = b['pose'][2]; vx, vy, w = v0[3 * k:3 * k + 3]
            qvel += [math.cos(t0) * vx + math.sin(t0) * vy, -math.sin(t0) * vx + math.cos(t0) * vy, w]
        for label, solref, sub in (('default_solref_sub10', None, 10), ('stiff_solref_sub100', [2e-4, 1.], 100)):
            mj = run(py, {'forward': f, 'substeps': sub, 'solref': solref, 'initial_qvel': qvel})
            ea = max(abs(a['theta'] - b['theta_rad']) for a, b in zip(mj['rows'], ref))
            ew = max(abs(a['omega'] - b['omega_rad_s']) for a, b in zip(mj['rows'], ref))
            ep = max(max(abs(p[0] - r['q'][3 * k]), abs(p[1] - r['q'][3 * k + 1]))
                     for a, r in zip(mj['rows'], ref) for k, p in enumerate(a['poses']))
            row = {'case': cid, 'variant': label, 'mujoco': mj['mujoco'], 'substep_s': mj['timestep_s'], 'equalities': mj['neq'],
                   'max_angle_error_rad': ea, 'max_omega_error_rad_s': ew, 'max_position_error_m': ep,
                   'max_constraint_violation_m': mj['max_violation_m'],
                   'final': {'theta_mujoco': mj['rows'][-1]['theta'], 'theta_native': ref[-1]['theta_rad']}}
            row['passed'] = {'angle': ea <= TOL['angle_rad'], 'omega': ew <= TOL['omega_rad_s'], 'position': ep <= TOL['position_m'],
                             'constraint': mj['max_violation_m'] <= TOL['constraint_violation_m']}
            out['cases'].append(row)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
