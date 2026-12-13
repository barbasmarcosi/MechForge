"""Request factories for the chrono_dynamics task (E017 Chrono slice).

Tolerance rule, fixed for every case before the Chrono comparison is evaluated:
- positions 1e-6 m, angles 1e-5 rad, velocities 1e-4 m/s, angular velocities 1e-3 rad/s
  (HHT, second order, dt/100 substeps on 1 ms samples);
- translational/angular accelerations: 0.2 % of the peak native magnitude (HHT
  accelerations converge more slowly than states), never below 1e-3;
- motor work and energy residual 1e-6 J; constraint violation 1e-9 (m or rad);
- prescribed speed: driver torque 1e-5 N*m and revolute reaction force 1e-3 N.
The acceleration scale is computed from the native reference only.
"""
import json
import math
import sys

from .planar_examples import fourbar, reciprocation, geared_yoke

CHRONO = {'substeps': 100, 'hht_alpha': -0.1, 'newton_abs_tol': 1e-12, 'newton_rel_tol': 1e-10,
          'newton_max_iters': 50, 'shaft_inertia_kg_m2': 1e-12}


def rotor(pendulum=False):
    length = .1 if pendulum else 0.
    return {'schema_version': 1, 'bodies': [{'id': 'crank', 'pose': [length, 0, 0], 'mass_kg': 1., 'inertia_kg_m2': .02}],
            'joints': [{'kind': 'revolute', 'a': 'ground', 'b': 'crank', 'anchor_a_m': [0, 0], 'anchor_b_m': [-length, 0]}],
            'driver_body': 'crank', 'length_scale_m': .1, 'gravity_m_s2': [0, -9.81 if pendulum else 0], 'loads': []}


def _accel_scale(rows):
    lin = ang = 0.
    for r in rows:
        for i, a in enumerate(r['a']):
            if i % 3 == 2: ang = max(ang, abs(a))
            else: lin = max(lin, abs(a))
    return max(2e-3 * lin, 1e-3), max(2e-3 * ang, 1e-3)


def forward_request(mechanism, dt=1e-3, steps=100, torque=.2, damping=.01, omega=1.):
    from .forward import simulate
    f = {'mechanism': mechanism, 'dt_s': dt, 'steps': steps, 'motor_torque_nm': torque,
         'motor_damping_nms': damping, 'initial_omega_rad_s': omega}
    lin, ang = _accel_scale(simulate(f)['rows'])
    tol = {'position_m': 1e-6, 'angle_rad': 1e-5, 'velocity_m_s': 1e-4, 'omega_rad_s': 1e-3,
           'acceleration_m_s2': lin, 'alpha_rad_s2': ang, 'work_j': 1e-6, 'constraint_violation': 1e-9,
           'energy_residual_j': 1e-6}
    return {'mode': 'forward', 'forward': f, 'reference_refinement': 10, 'chrono': dict(CHRONO),
            'tolerances': tol, 'timeout_s': 600}


def prescribed_request(mechanism, rpm=60, samples=360):
    from .planar import Mechanism
    lin, ang = _accel_scale(Mechanism(mechanism).simulate(rpm, samples)['rows'])
    tol = {'position_m': 1e-6, 'angle_rad': 1e-5, 'velocity_m_s': 1e-4, 'omega_rad_s': 1e-3,
           'acceleration_m_s2': lin, 'alpha_rad_s2': ang, 'driver_torque_nm': 1e-5,
           'reaction_force_n': 1e-3, 'constraint_violation': 1e-9}
    return {'mode': 'prescribed_speed', 'mechanism': mechanism, 'rpm': rpm, 'samples': samples,
            'chrono': dict(CHRONO), 'tolerances': tol, 'timeout_s': 600}


def loaded_fourbar():
    m = fourbar()
    m['loads'] = [{'body': 'rocker', 'wrench_com': [0, 0, -0.05]}]
    return m


def cases():
    """Development cases (used while building the adapter) and held-out cases (not run before the rule was fixed)."""
    return {
        'forward_rotor': ('development', forward_request(rotor(), dt=.002, torque=.04)),
        'forward_pendulum': ('development', forward_request(rotor(True), dt=.002, torque=.04)),
        'forward_fourbar': ('development', forward_request(fourbar())),
        'forward_slider_crank': ('development', forward_request(reciprocation('slider_crank'))),
        'forward_geared_yoke': ('development', forward_request(geared_yoke())),
        'prescribed_fourbar': ('development', prescribed_request(fourbar())),
        'prescribed_slider_crank': ('development', prescribed_request(reciprocation('slider_crank'))),
        'prescribed_scotch_yoke': ('development', prescribed_request(reciprocation('scotch_yoke'))),
        'prescribed_geared_yoke': ('development', prescribed_request(geared_yoke())),
        'heldout_forward_slider_crank_braking': ('held_out', forward_request(reciprocation('slider_crank'), torque=-.05, damping=.02, omega=4.)),
        'heldout_forward_loaded_fourbar': ('held_out', forward_request(loaded_fourbar(), steps=200, torque=.5, damping=.005, omega=2.)),
        'heldout_prescribed_loaded_fourbar_120rpm': ('held_out', prescribed_request(loaded_fourbar(), rpm=120, samples=360)),
        'heldout_prescribed_geared_yoke_300rpm': ('held_out', prescribed_request(geared_yoke(), rpm=300, samples=360)),
    }


# E030: substep self-convergence policy. Fixed before the E030 held-out cases below were run:
# double the HHT substeps (from 100, cap 400) until the Chrono-only Richardson estimate of every
# state/work metric, and Chrono's own energy balance, is at most half of its tolerance.
# Tolerances are the E017 rule above, unchanged.
POLICY = {'kind': 'self_convergence', 'safety': 0.5, 'max_substeps': 400}


def with_policy(spec):
    return {**spec, 'substep_policy': dict(POLICY)}


def convergence_cases():
    """E030. The former E017 held-out loaded four-bar is development here: its substep study was seen
    before the policy was written. The heldout2_* cases were declared in code before any run.
    heavy_rocker was declared with steps=300, which the native reference rejects (300 x refinement 10
    exceeds its 2000-step cap); it was changed to 200 before it ever ran."""
    braking = forward_request(geared_yoke(), steps=200, torque=-.1, damping=.02, omega=5.)
    heavy = loaded_fourbar()
    heavy['loads'] = [{'body': 'rocker', 'wrench_com': [0, 0, -0.1]}]
    return {
        'dev_forward_loaded_fourbar': ('development', with_policy(forward_request(loaded_fourbar(), steps=200, torque=.5, damping=.005, omega=2.))),
        'dev_forward_fourbar': ('development', with_policy(forward_request(fourbar()))),
        'heldout2_forward_loaded_fourbar_fast': ('held_out', with_policy(forward_request(loaded_fourbar(), steps=200, torque=.8, damping=.01, omega=3.))),
        'heldout2_forward_heavy_rocker_fourbar': ('held_out', with_policy(forward_request(heavy, steps=200, torque=.3, damping=.005, omega=1.5))),
        'heldout2_forward_geared_yoke_braking': ('held_out', with_policy(braking)),
        'heldout2_forward_slider_crank_fast': ('held_out', with_policy(forward_request(reciprocation('slider_crank'), steps=200, torque=.3, damping=.005, omega=6.))),
    }


def run_all(folder, which='e017'):
    """Execute every case through the auditable run contract; return a compact summary."""
    from pathlib import Path
    from .run import execute
    summary = {}
    for name, (split, spec) in (cases() if which == 'e017' else convergence_cases()).items():
        manifest = execute({'schema_version': 1, 'task': 'chrono_dynamics', 'spec': spec}, Path(folder) / name)
        result = json.loads((Path(folder) / name / 'result.json').read_text())
        s = result['summary']
        summary[name] = {'split': split, 'status': manifest['status'], 'max_errors': s['max_errors'],
                         'tolerances': s['tolerances'], 'failed_metrics': s['failed_metrics'],
                         'excluded_from_gate': s.get('excluded_from_gate'), 'chrono_model': s.get('chrono_model'),
                         'substep_policy': s.get('substep_policy'),
                         'backend': manifest['backend'], 'result_sha256': manifest['artifacts_sha256']['result.json']}
    return summary


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        print(json.dumps(run_all(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'e017'), indent=1, sort_keys=True))
    else:
        print(json.dumps({'schema_version': 1, 'task': 'chrono_dynamics', 'spec': {**cases(), **convergence_cases()}[sys.argv[1]][1]}, indent=1))
