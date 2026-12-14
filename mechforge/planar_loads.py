"""Transfer planar inverse-dynamics reactions to simultaneous structural load snapshots."""
import math

import numpy as np

from .planar import Mechanism, perp, rot, vector

ROWS_PER_JOINT = {'revolute': 2, 'prismatic': 2, 'point_on_line': 1, 'angle_ratio': 1}


def validate_tolerances(limits):
    if (not isinstance(limits, dict) or limits.keys() != {'force_n', 'moment_nm'}
            or not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in limits.values())):
        raise ValueError('Declare positive load-balance tolerances in force_n and moment_nm')


def _joint_actions(joint, q_by_body, multipliers):
    """World forces and free couples at their application points on each side."""
    kind = joint['kind']
    a, b = q_by_body[joint['a']], q_by_body[joint['b']]
    if kind == 'angle_ratio':
        torque = multipliers[0]
        return a[:2], b[:2], np.zeros(2), -joint['ratio'] * torque, torque
    pb = b[:2] + rot(b[2]) @ joint['anchor_b_m']
    # A slot or guide transmits force at the instantaneous contact station on its line.
    if kind == 'revolute':
        pa = a[:2] + rot(a[2]) @ joint['anchor_a_m']
        return pa, pb, multipliers, 0., 0.
    force = multipliers[0] * (rot(a[2]) @ perp(joint['axis_a']))
    couple = multipliers[1] if kind == 'prismatic' else 0.
    return pb, pb, force, -couple, couple


def transfer(graph, rows, limits):
    """Reconstruct sampled load systems in world coordinates with Newton–Euler balance."""
    validate_tolerances(limits)
    model = Mechanism(graph)
    if not rows:
        raise ValueError('Load transfer requires at least one sample')
    samples = []
    peaks = dict(force_n=0., moment_nm=0.)
    for row in rows:
        q = vector(row['q'], model.n)
        acceleration = vector(row['a'], model.n)
        multipliers = vector(row['constraint_multipliers'],
                             1 + sum(ROWS_PER_JOINT[j['kind']] for j in model.joints))
        poses = {body: q[i:i+3] for body, i in model.index.items()}
        poses['ground'] = np.zeros(3)
        by_body = {}
        for body, i in model.index.items():
            pos = poses[body][:2]
            gravity = model.mass[i] * model.gravity
            external = model.external[i:i+3]
            inertia = -model.mass[i:i+3] * acceleration[i:i+3]
            by_body[body] = [
                _action('gravity', pos, gravity, 0.),
                _action('external_com', pos, external[:2], external[2]),
                _action('inertia', pos, inertia[:2], inertia[2]),
            ]
        index = 0
        for joint_index, joint in enumerate(model.joints):
            count = ROWS_PER_JOINT[joint['kind']]
            pa, pb, fb, ca, cb = _joint_actions(joint, poses, multipliers[index:index+count])
            index += count
            label = f'joint:{joint_index}'
            if joint['a'] != 'ground':
                by_body[joint['a']].append(_action(label, pa, -fb, ca))
            if joint['b'] != 'ground':
                by_body[joint['b']].append(_action(label, pb, fb, cb))
        by_body[model.driver].append(_action('prescribed_driver', poses[model.driver][:2],
                                             np.zeros(2), multipliers[-1]))
        bodies = {}
        for body, actions in by_body.items():
            center = poses[body][:2]
            fx = fy = moment = 0.
            for action in actions:
                x, y = np.asarray(action['point_m']) - center
                dx, dy = action['force_n']
                fx += dx
                fy += dy
                moment += action['couple_nm'] + float(x*dy - y*dx)
            peaks['force_n'] = max(peaks['force_n'], math.hypot(fx, fy))
            peaks['moment_nm'] = max(peaks['moment_nm'], abs(moment))
            bodies[body] = {'pose_planar_si': poses[body].tolist(), 'actions': actions,
                            'residual_force_n': [fx, fy], 'residual_moment_nm': moment}
        samples.append({'input_angle_rad': float(row['theta_rad']), 'bodies': bodies})
    failed = [k for k, v in peaks.items() if v > limits[k]]
    return {'schema_version': 1, 'status': 'failed' if failed else 'verified',
            'basis': 'Sampled rigid planar inverse dynamics with ideal reaction points and inertia loads',
            'limits': limits, 'max_balance_residual': peaks, 'failed_metrics': failed, 'samples': samples}


def _action(source, point, force, couple):
    return {'source': source, 'point_m': point.tolist(), 'force_n': force.tolist(), 'couple_nm': float(couple)}
