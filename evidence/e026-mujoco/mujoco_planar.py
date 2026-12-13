"""MuJoCo forward run of a revolute-only MechForge planar mechanism (absolute coordinates).

Angles are given in radians (MuJoCo defaults to degrees in MJCF). Each body gets slide-x, slide-y and hinge-z joints at its centre of mass; every MechForge revolute
joint becomes a MuJoCo `connect` equality (a soft constraint, as MuJoCo solves all constraints).
Motor torque and viscous damping act on the driver body's hinge. RK4 with fixed substeps.
stdin: {"forward": <MechForge forward spec>, "substeps": int, "solref": [timeconst, dampratio] | null}
stdout: JSON with sampled theta/omega of the driver, body poses and the largest constraint violation.
"""
import json
import math
import sys

import mujoco
import numpy as np


def mjcf(mech, f, dt, solref):
    eq = []; bodies = []
    for b in mech['bodies']:
        x, y, t = b['pose']; I = b['inertia_kg_m2']
        damp = f['motor_damping_nms'] if b['id'] == mech['driver_body'] else 0.
        bodies.append(f'''<body name="{b['id']}" pos="{x!r} {y!r} 0" euler="0 0 {t!r}">
  <inertial pos="0 0 0" mass="{b['mass_kg']!r}" diaginertia="{I!r} {I!r} {I!r}"/>
  <joint name="{b['id']}_x" type="slide" axis="1 0 0"/><joint name="{b['id']}_y" type="slide" axis="0 1 0"/>
  <joint name="{b['id']}_t" type="hinge" axis="0 0 1" ref="{t!r}" damping="{damp!r}"/>
</body>''')
    sr = '' if solref is None else f' solref="{solref[0]!r} {solref[1]!r}"'
    for j in mech['joints']:
        if j['kind'] != 'revolute':
            raise ValueError('revolute joints only')
        a, b, pa, pb = j['a'], j['b'], j['anchor_a_m'], j['anchor_b_m']
        if b == 'ground':
            a, b, pa, pb = b, a, pb, pa
        # body1 is never ground; its anchor is in its own frame.
        other = '' if a == 'ground' else f' body2="{a}"'
        eq.append(f'<connect body1="{b}"{other} anchor="{pb[0]!r} {pb[1]!r} 0"{sr}/>')
    g = mech['gravity_m_s2']
    return f'''<mujoco><compiler angle="radian"/><option timestep="{dt!r}" integrator="RK4" gravity="{g[0]!r} {g[1]!r} 0"/>
<worldbody>{''.join(bodies)}</worldbody><equality>{''.join(eq)}</equality></mujoco>'''


def main():
    req = json.load(sys.stdin); f = req['forward']; mech = f['mechanism']; n = req['substeps']
    xml = mjcf(mech, f, f['dt_s'] / n, req.get('solref'))
    m = mujoco.MjModel.from_xml_string(xml); d = mujoco.MjData(m)
    drv = m.joint(mech['driver_body'] + '_t'); dof = drv.dofadr[0]; qa = drv.qposadr[0]
    d.qvel[dof] = f['initial_omega_rad_s']
    # Bodies other than the driver start at rest in absolute coordinates only for a single body; for
    # linkages the initial velocities must satisfy the constraints, so project with the native tangent.
    if 'initial_qvel' in req:
        d.qvel[:] = req['initial_qvel']
    mujoco.mj_forward(m, d)
    rows = []
    for i in range(f['steps'] + 1):
        viol = float(np.max(np.abs(d.efc_pos[:d.nefc]))) if d.nefc else 0.
        rows.append({'t': d.time, 'theta': float(d.qpos[qa]), 'omega': float(d.qvel[dof]),
                     'poses': [[float(d.xpos[k][0]), float(d.xpos[k][1]),
                                math.atan2(float(d.xmat[k][3]), float(d.xmat[k][0]))] for k in range(1, m.nbody)],
                     'violation_m': viol})
        if i == f['steps']:
            break
        for _ in range(n):
            d.qfrc_applied[dof] = f['motor_torque_nm']
            mujoco.mj_step(m, d)
    print(json.dumps({'mujoco': mujoco.__version__, 'nq': m.nq, 'neq': m.neq, 'timestep_s': m.opt.timestep, 'rows': rows,
                      'max_violation_m': max(r['violation_m'] for r in rows), 'xml': xml}))


if __name__ == '__main__':
    main()
