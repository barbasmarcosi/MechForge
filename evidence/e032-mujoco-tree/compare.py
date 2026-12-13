"""E032: MuJoCo in minimal coordinates against the native solver at dt/10.

Usage (repo root, core interpreter): PYTHONPATH=. python evidence/e032-mujoco-tree/compare.py MUJOCO_PYTHON > compare.out.json
Declared before this run (unchanged E017/E026 tolerances): angle 1e-5 rad, omega 1e-3 rad/s,
position 1e-6 m, constraint violation 1e-9 m. Cases: forward_pendulum and forward_fourbar (as E026)
and the E017 heldout_forward_loaded_fourbar. Settings:
  tree_default_sub10   MuJoCo defaults, 10 substeps per 1 ms sample (as E026)
  tree_stiff_sub100    solref (2e-4 s, 1), 100 substeps (as E026)
  tree_stiffer_sub100  solref (2e-5 s, 1) = 2 x substep, solimp (0.9999, 0.9999, 0.001, 0.5, 2), 100 substeps
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from mechforge.chrono_examples import cases
from mechforge.forward import simulate

TOL = {'angle_rad': 1e-5, 'omega_rad_s': 1e-3, 'position_m': 1e-6, 'constraint_violation_m': 1e-9}
SETTINGS = (('tree_default_sub10', None, None, 10), ('tree_stiff_sub100', [2e-4, 1.], None, 100),
            ('tree_stiffer_sub100', [2e-5, 1.], [0.9999, 0.9999, 0.001, 0.5, 2.], 100))
HERE = Path(__file__).resolve().parent


def run(py, req):
    p = subprocess.run([py, '-I', str(HERE / 'mujoco_tree.py')], input=json.dumps(req), capture_output=True, text=True, timeout=900)
    if p.returncode:
        raise RuntimeError(p.stderr[-2000:])
    return json.loads(p.stdout)


def hinge_rates(mech, v0):
    """Relative angular velocity of each tree body with respect to its parent, from the native state."""
    sys.path.insert(0, str(HERE))
    from mujoco_tree import tree  # pure Python part, no mujoco import needed at call time
    parent, _, order, _ = tree(mech)
    w = {b['id']: v0[3 * k + 2] for k, b in enumerate(mech['bodies'])}; w['ground'] = 0.
    return {b: w[b] - w[parent[b]] for b in order}


def main(py):
    out = {'tolerances': TOL, 'cases': []}
    allc = cases()
    for cid in ('forward_pendulum', 'forward_fourbar', 'heldout_forward_loaded_fourbar'):
        f = allc[cid][1]['forward']
        ref = simulate({**f, 'dt_s': f['dt_s'] / 10, 'steps': f['steps'] * 10})['rows'][::10]
        ids = [b['id'] for b in f['mechanism']['bodies']]
        rates = hinge_rates(f['mechanism'], ref[0]['v'])
        for label, solref, solimp, sub in SETTINGS:
            mj = run(py, {'forward': f, 'substeps': sub, 'solref': solref, 'solimp': solimp, 'initial_hinge_qvel': rates})
            ea = max(abs(a['theta'] - b['theta_rad']) for a, b in zip(mj['rows'], ref))
            ew = max(abs(a['omega'] - b['omega_rad_s']) for a, b in zip(mj['rows'], ref))
            ep = max(max(abs(a['poses'][bid][0] - r['q'][3 * k]), abs(a['poses'][bid][1] - r['q'][3 * k + 1]))
                     for a, r in zip(mj['rows'], ref) for k, bid in enumerate(ids))
            row = {'case': cid, 'variant': label, 'mujoco': mj['mujoco'], 'substep_s': mj['timestep_s'], 'equalities': mj['neq'],
                   'closures': mj['closures'], 'max_angle_error_rad': ea, 'max_omega_error_rad_s': ew, 'max_position_error_m': ep,
                   'max_constraint_violation_m': mj['max_violation_m']}
            row['passed'] = {'angle': ea <= TOL['angle_rad'], 'omega': ew <= TOL['omega_rad_s'], 'position': ep <= TOL['position_m'],
                             'constraint': mj['max_violation_m'] <= TOL['constraint_violation_m']}
            out['cases'].append(row)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
