"""E017/E019: Project Chrono cross-check of MechForge planar graphs.

The MechForge graph (bodies, joints, loads) is rebuilt as Chrono 3D bodies, planar
mates, generic in-plane mates, shafts+gear for angular ratios, an RSDA damper and a
rotation motor (prescribed speed). Chrono assembles and integrates its own equations
(HHT, SparseQR). Shared inputs: the graph description and the initial generalized
velocities (computed by the native kinematic solver and passed as initial state).

Two modes:
- forward: constant motor torque + viscous damping, compared with E011 RK4 run at a
  refined step (reference_refinement) and subsampled to the comparison grid.
- prescribed_speed: constant driver speed over one revolution, compared with E008
  inverse dynamics: pose/velocity/acceleration, driver torque and joint reactions.

Tolerances are inputs declared before execution. A failed or unavailable backend is
reported as such; it is never converted into a passed comparison.
"""
import math

from .backends import BACKENDS, run_worker

FORWARD_METRICS = ('position_m', 'angle_rad', 'velocity_m_s', 'omega_rad_s', 'acceleration_m_s2',
                   'alpha_rad_s2', 'work_j', 'constraint_violation', 'energy_residual_j')
PRESCRIBED_METRICS = ('position_m', 'angle_rad', 'velocity_m_s', 'omega_rad_s', 'acceleration_m_s2',
                      'alpha_rad_s2', 'driver_torque_nm', 'reaction_force_n', 'constraint_violation')
CHRONO_KEYS = {'substeps', 'hht_alpha', 'newton_abs_tol', 'newton_rel_tol', 'newton_max_iters', 'shaft_inertia_kg_m2'}


def _positive(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def _check_chrono(c):
    if set(c) != CHRONO_KEYS:
        raise ValueError('chrono settings require ' + ', '.join(sorted(CHRONO_KEYS)))
    if type(c['substeps']) is not int or not 1 <= c['substeps'] <= 500:
        raise ValueError('substeps must be an int in 1..500')
    if not -1 / 3 <= c['hht_alpha'] <= 0:
        raise ValueError('HHT alpha must be in [-1/3, 0]')
    if type(c['newton_max_iters']) is not int or not 1 <= c['newton_max_iters'] <= 100:
        raise ValueError('newton_max_iters must be in 1..100')
    for k in ('newton_abs_tol', 'newton_rel_tol', 'shaft_inertia_kg_m2'):
        if not _positive(c[k]):
            raise ValueError(k + ' must be positive')


POLICY_METRICS = ('position_m', 'angle_rad', 'velocity_m_s', 'omega_rad_s', 'work_j')


def _check_policy(p, chrono):
    if set(p) != {'kind', 'safety', 'max_substeps'} or p['kind'] != 'self_convergence':
        raise ValueError('substep_policy requires kind=self_convergence, safety, max_substeps')
    if not _positive(p['safety']) or p['safety'] > 1:
        raise ValueError('substep_policy safety must be in (0, 1]')
    if type(p['max_substeps']) is not int or not 2 * chrono['substeps'] <= p['max_substeps'] <= 500:
        raise ValueError('max_substeps must be an int in [2*substeps, 500]')


def _self_estimate(m, coarse, fine):
    """Richardson error estimate of the finer run from two Chrono runs only: |fine-coarse|/3 (second order)."""
    import numpy as np
    est = dict.fromkeys(POLICY_METRICS, 0.)
    for a, b in zip(coarse, fine):
        qx, qa = _split(m, np.array(b['q']) - np.array(a['q']))
        vx, va = _split(m, np.array(b['v']) - np.array(a['v']))
        vals = {'position_m': np.max(abs(qx)), 'angle_rad': np.max(abs(qa)), 'velocity_m_s': np.max(abs(vx)),
                'omega_rad_s': np.max(abs(va)), 'work_j': abs(b['motor_net_work_j'] - a['motor_net_work_j'])}
        for k, v in vals.items():
            est[k] = max(est[k], float(v) / 3)
    E0 = fine[0]['kinetic_j'] + fine[0]['potential_j']
    est['energy_residual_j'] = max(abs(r['kinetic_j'] + r['potential_j'] - E0 - r['motor_net_work_j']) for r in fine)
    return est


def _self_convergence(payload, policy, limits, timeout):
    """Double the substeps until the Chrono-only error estimate is below safety*tolerance or the cap is reached.

    Declared before any comparison: the native reference never enters the choice. The run that is
    compared is the finer of the last pair. energy_residual_j is Chrono's own balance of the finer run."""
    from .planar import Mechanism
    m = Mechanism(payload['mechanism'])
    s = payload['substeps']
    coarse = run_worker('dynamics', BACKENDS['chrono']['worker'], payload, timeout)
    history = []
    while True:
        if coarse['status'] != 'executed':
            return coarse, {'policy': policy, 'history': history, 'converged': False, 'chosen_substeps': s}
        fine = run_worker('dynamics', BACKENDS['chrono']['worker'], {**payload, 'substeps': 2 * s}, timeout)
        if fine['status'] != 'executed':
            return fine, {'policy': policy, 'history': history, 'converged': False, 'chosen_substeps': 2 * s}
        est = _self_estimate(m, coarse['output']['rows'], fine['output']['rows'])
        over = [k for k, v in est.items() if v > policy['safety'] * limits[k]]
        history.append({'coarse_substeps': s, 'fine_substeps': 2 * s, 'estimate': est, 'over_safety': over})
        if not over or 4 * s > policy['max_substeps']:
            return fine, {'policy': policy, 'history': history, 'converged': not over, 'chosen_substeps': 2 * s}
        s, coarse = 2 * s, fine


def _initial_velocity(mech, omega):
    import numpy as np
    from .planar import Mechanism
    m = Mechanism(mech)
    q0 = m.initial
    _, J, _ = m.equations(q0, q0[m.index[m.driver] + 2])
    rhs = np.zeros(m.n); rhs[-1] = omega
    v, _ = m.solve_linear(J, rhs)
    return m, v.tolist()


def _split(m, vec):
    import numpy as np
    vec = np.asarray(vec, dtype=float)
    xy = np.arange(m.n) % 3 != 2
    return vec[xy], vec[~xy]


def _reaction_error(joints, row_of, reactions, multipliers, angles=None):
    """Compare translational constraint forces on body b in world coordinates."""
    import numpy as np
    from .planar import perp, rot

    kinds = {'revolute'} if angles is None else {'revolute', 'prismatic', 'point_on_line'}
    remaining = {i for i, joint in enumerate(joints) if joint['kind'] in kinds}
    worst = 0.
    for rec in reactions:
        index = rec['joint_index']
        if type(index) is not int or not 0 <= index < len(joints):
            raise ValueError('Invalid reaction joint index')
        joint = joints[index]
        if joint['kind'] not in kinds:
            continue
        if index not in remaining:
            raise ValueError('Duplicate joint reaction')
        remaining.remove(index)
        i = row_of[index]
        if joint['kind'] == 'revolute':
            reference = np.asarray(multipliers[i:i + 2])
        else:
            reference = multipliers[i] * (rot(angles[joint['a']]) @ perp(joint['axis_a']))
        force = np.asarray(rec['force_on_b_n'])
        if force.shape != (2,) or reference.shape != (2,) or not np.isfinite(force-reference).all():
            raise ValueError('Invalid joint force vector')
        worst = max(worst, float(np.max(abs(force-reference))))
    if remaining:
        raise ValueError('Missing joint reactions')
    return worst


def search(spec):
    import numpy as np
    mode = spec.get('mode')
    if mode == 'forward':
        expected = {'mode', 'forward', 'reference_refinement', 'chrono', 'tolerances', 'timeout_s'}
        if 'substep_policy' in spec:
            expected.add('substep_policy')
            _check_policy(spec['substep_policy'], spec['chrono'])
        metrics = FORWARD_METRICS
    elif mode == 'prescribed_speed':
        expected = {'mode', 'mechanism', 'rpm', 'samples', 'chrono', 'tolerances', 'timeout_s'}
        if 'horizon' in spec:
            expected.add('horizon')
            if not isinstance(spec['horizon'], dict) or spec['horizon'].keys() != {'motor_revolutions', 'periodic'}:
                raise ValueError('Invalid prescribed-speed horizon')
        metrics = PRESCRIBED_METRICS
    else:
        raise ValueError('mode must be forward or prescribed_speed')
    if set(spec) != expected:
        raise ValueError('Expected fields: ' + ', '.join(sorted(expected)))
    limits = spec['tolerances']
    if set(limits) != set(metrics) or not all(_positive(v) for v in limits.values()):
        raise ValueError('Explicit positive tolerances required for every metric: ' + ', '.join(metrics))
    if not _positive(spec['timeout_s']) or spec['timeout_s'] > 1800:
        raise ValueError('timeout_s must be in (0, 1800]')
    _check_chrono(spec['chrono'])

    if mode == 'forward':
        from .forward import simulate
        f = spec['forward']
        r = spec['reference_refinement']
        if type(r) is not int or not 1 <= r <= 50:
            raise ValueError('reference_refinement must be an int in 1..50')
        if type(f['steps']) is not int or not 1 <= f['steps'] <= 500:
            raise ValueError('Chrono comparison capped at 500 samples')
        reference = simulate(f)  # native trajectory at the requested step, retained as-is
        fine = simulate({**f, 'dt_s': f['dt_s'] / r, 'steps': f['steps'] * r}) if r > 1 else reference
        ref_rows = fine['rows'][::r]
        m, v0 = _initial_velocity(f['mechanism'], f['initial_omega_rad_s'])
        payload = {'mode': 'forward', 'mechanism': f['mechanism'], 'dt_s': f['dt_s'], 'steps': f['steps'],
                   'motor_torque_nm': f['motor_torque_nm'], 'motor_damping_nms': f['motor_damping_nms'],
                   'omega_rad_s': f['initial_omega_rad_s'], 'initial_v': v0, 'initial_a': ref_rows[0]['a'], 'step_control': False,
                   **spec['chrono']}
    else:
        from .planar import Mechanism
        rpm, samples = spec['rpm'], spec['samples']
        horizon = spec.get('horizon', {})
        reference = Mechanism(spec['mechanism']).simulate(rpm, samples, **horizon)
        ref_rows = reference['rows']
        omega = rpm * 2 * math.pi / 60
        m, v0 = _initial_velocity(spec['mechanism'], omega)
        payload = {'mode': 'prescribed_speed', 'mechanism': spec['mechanism'],
                   'dt_s': 2 * math.pi * horizon.get('motor_revolutions', 1) / omega / samples,
                   'steps': samples, 'motor_torque_nm': 0.0, 'motor_damping_nms': 0.0, 'omega_rad_s': omega,
                   'initial_v': v0, 'initial_a': ref_rows[0]['a'], 'step_control': False, **spec['chrono']}

    policy_record = None
    if mode == 'forward' and 'substep_policy' in spec:
        run, policy_record = _self_convergence(payload, spec['substep_policy'], limits, spec['timeout_s'])
    else:
        run = run_worker('dynamics', BACKENDS['chrono']['worker'], payload, spec['timeout_s'])
    base = {'schema_version': 1, 'mode': mode, 'backend_descriptor': BACKENDS['chrono'], 'worker_run': {k: v for k, v in run.items() if k != 'output'},
            'reference': reference, 'winner': None}
    limitations = [
        'Chrono receives the same idealized planar graph (rigid bodies, ideal bilateral joints, constant COM wrenches); agreement verifies the numerical/dynamic formulation, not physical hardware.',
        'Initial generalized velocities and accelerations (consistent initial conditions) come from the native solver; Chrono 10 has no initial acceleration solve with velocity-dependent terms. Row 0 accelerations are therefore excluded from the gate; Chrono solves its own constraints, mass matrix and integration thereafter.',
        'Angular ratios use Chrono shafts with a small declared inertia (shaft_inertia_kg_m2) that the native model does not have.',
        'HHT accelerations are less accurate than positions/velocities; acceleration tolerances must reflect that. Sampled comparison only, no continuous error bound.']
    if policy_record is not None:
        limitations.append('Substeps were chosen by the declared self-convergence policy, which compares Chrono runs with each other only '
                           '(Richardson estimate |x(2s)-x(s)|/3 for a second-order method); the native reference is not used to choose them.')
    if run['status'] != 'executed':
        summary = {'status': 'backend_' + run['status'], 'failed_metrics': None, 'max_errors': None, 'tolerances': limits,
                   'substep_policy': policy_record}
        return {**base, 'backend': {}, 'summary': summary, 'chrono_rows': None, 'limitations': limitations}

    out = run['output']
    rows = out['rows']
    if len(rows) != len(ref_rows):
        raise RuntimeError('Chrono returned %d rows, expected %d' % (len(rows), len(ref_rows)))
    errs = dict.fromkeys(metrics, 0.)
    E0 = rows[0]['kinetic_j'] + rows[0]['potential_j']
    joints = (spec['mechanism'] if mode == 'prescribed_speed' else spec['forward']['mechanism'])['joints']
    row_of = []  # first multiplier row of each joint in the native ordering
    k = 0
    for j in joints:
        row_of.append(k)
        k += {'revolute': 2, 'prismatic': 2, 'point_on_line': 1, 'angle_ratio': 1}[j['kind']]
    initial = {}
    if mode == 'prescribed_speed':
        # Row 0 torque/reactions are read before any dynamic step (no Chrono solve yet);
        # reported separately, not mixed into the gate.
        initial['row0_driver_torque_error_nm'] = abs(rows[0]['motor_torque_nm'] - ref_rows[0]['driver_torque_nm'])
    for index, (ref, ch) in enumerate(zip(ref_rows, rows)):
        qx, qa = _split(m, np.array(ch['q']) - np.array(ref['q']))
        vx, va = _split(m, np.array(ch['v']) - np.array(ref['v']))
        ax, aa = _split(m, np.array(ch['a']) - np.array(ref['a']))
        vals = {'position_m': np.max(abs(qx)), 'angle_rad': np.max(abs(qa)), 'velocity_m_s': np.max(abs(vx)),
                'omega_rad_s': np.max(abs(va)), 'constraint_violation': ch['constraint_violation_inf']}
        if index > 0:  # row 0 accelerations are the shared initial condition
            vals.update(acceleration_m_s2=np.max(abs(ax)), alpha_rad_s2=np.max(abs(aa)))
        if mode == 'forward':
            vals['work_j'] = abs(ch['motor_net_work_j'] - ref['motor_net_work_j'])
            vals['energy_residual_j'] = abs(ch['kinetic_j'] + ch['potential_j'] - E0 - ch['motor_net_work_j'])
        elif index > 0:
            vals['driver_torque_nm'] = abs(ch['motor_torque_nm'] - ref['driver_torque_nm'])
            angles = {body: ref['q'][i + 2] for body, i in m.index.items()}
            angles['ground'] = 0.
            vals['reaction_force_n'] = _reaction_error(joints, row_of, ch['reactions'],
                                                       ref['constraint_multipliers'], angles)
        for key, value in vals.items():
            value = float(value)
            if not math.isfinite(value):
                raise ValueError('Nonfinite comparison metric ' + key)
            errs[key] = max(errs[key], value)
    failed = [key for key in metrics if errs[key] > limits[key]]
    summary = {'status': 'comparison_failed' if failed else 'comparison_passed', 'max_errors': errs,
               'tolerances': limits, 'failed_metrics': failed, 'chrono_model': out['model'],
               'chrono_wall_time_s': out['wall_time_s'], 'excluded_from_gate': initial}
    if mode == 'forward':
        summary['reference_refinement'] = spec['reference_refinement']
        summary['substep_policy'] = policy_record
    return {**base, 'backend': out['backend'], 'summary': summary, 'winner': None if failed else summary,
            'chrono_rows': rows, 'reference_rows_compared': ref_rows if mode == 'forward' else None,
            'limitations': limitations}
