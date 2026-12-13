"""MuJoCo forward run of a revolute-only MechForge mechanism in minimal (tree) coordinates.

A spanning tree from ground over the revolute joints becomes nested MJCF bodies with one hinge each
(exact, generalized-coordinate joints). Only revolute joints left outside the tree (loop closures)
become `connect` equalities, which MuJoCo solves as soft constraints. Each body frame sits at its
centre of mass with the body's initial orientation; hinge qpos 0 is the initial configuration.
Motor torque and viscous damping act on the driver's hinge, which must connect it to ground.
Constant COM wrenches (`loads`) are applied with xfrc_applied (world frame, at the body's centre of mass).
stdin: {"forward": spec, "substeps": int, "solref": [tc, ratio] | null, "solimp": [5 numbers] | null,
        "initial_hinge_qvel": {body: relative angular velocity}}
"""
import json
import math
import sys



def tree(mech):
    joints = mech['joints']; parent = {}; via = {}; order = []; frontier = ['ground']; used = set()
    while frontier:
        p = frontier.pop(0)
        for k, j in enumerate(joints):
            if k in used or j['kind'] != 'revolute' or p not in (j['a'], j['b']):
                continue
            c = j['b'] if j['a'] == p else j['a']
            if c in parent or c == 'ground':
                continue
            used.add(k); parent[c] = p; via[c] = k; order.append(c); frontier.append(c)
    closures = [k for k, j in enumerate(joints) if k not in used]
    for k in closures:
        if joints[k]['kind'] != 'revolute':
            raise ValueError('revolute joints only')
    return parent, via, order, closures


def mjcf(mech, f, dt, solref, solimp):
    pose = {b['id']: b['pose'] for b in mech['bodies']}; pose['ground'] = [0., 0., 0.]
    info = {b['id']: b for b in mech['bodies']}
    parent, via, order, closures = tree(mech)
    if parent.get(mech['driver_body']) != 'ground':
        raise ValueError('driver must hinge on ground')
    kids = {}
    for c in order:
        kids.setdefault(parent[c], []).append(c)

    def anchor(k, body):
        j = mech['joints'][k]
        return j['anchor_a_m'] if j['a'] == body else j['anchor_b_m']

    def emit(b):
        px, py, pt = pose[parent[b]]; x, y, t = pose[b]
        c, s = math.cos(pt), math.sin(pt); dx, dy = x - px, y - py
        rx, ry, rt = c * dx + s * dy, -s * dx + c * dy, t - pt  # pose relative to parent frame
        I = info[b]['inertia_kg_m2']; ax = anchor(via[b], b)
        damp = f['motor_damping_nms'] if b == mech['driver_body'] else 0.
        inner = ''.join(emit(k) for k in kids.get(b, []))
        return (f'<body name="{b}" pos="{rx!r} {ry!r} 0" euler="0 0 {rt!r}">'
                f'<inertial pos="0 0 0" mass="{info[b]["mass_kg"]!r}" diaginertia="{I!r} {I!r} {I!r}"/>'
                f'<joint name="{b}_h" type="hinge" axis="0 0 1" pos="{ax[0]!r} {ax[1]!r} 0" damping="{damp!r}"/>{inner}</body>')
    sr = '' if solref is None else f' solref="{solref[0]!r} {solref[1]!r}"'
    si = '' if solimp is None else ' solimp="' + ' '.join(repr(v) for v in solimp) + '"'
    eq = []
    for k in closures:
        j = mech['joints'][k]; a, b, pa, pb = j['a'], j['b'], j['anchor_a_m'], j['anchor_b_m']
        if b == 'ground':
            a, b, pa, pb = b, a, pb, pa
        other = '' if a == 'ground' else f' body2="{a}"'
        eq.append(f'<connect body1="{b}"{other} anchor="{pb[0]!r} {pb[1]!r} 0"{sr}{si}/>')
    g = mech['gravity_m_s2']
    return (f'<mujoco><compiler angle="radian"/><option timestep="{dt!r}" integrator="RK4" gravity="{g[0]!r} {g[1]!r} 0"/>'
            f'<worldbody>{"".join(emit(k) for k in kids.get("ground", []))}</worldbody><equality>{"".join(eq)}</equality></mujoco>'), closures


def main():
    import mujoco
    import numpy as np
    req = json.load(sys.stdin); f = req['forward']; mech = f['mechanism']; n = req['substeps']
    xml, closures = mjcf(mech, f, f['dt_s'] / n, req.get('solref'), req.get('solimp'))
    m = mujoco.MjModel.from_xml_string(xml); d = mujoco.MjData(m)
    for b, w in req['initial_hinge_qvel'].items():
        d.qvel[m.joint(b + '_h').dofadr[0]] = w
    drv = m.joint(mech['driver_body'] + '_h'); dof = drv.dofadr[0]; qa = drv.qposadr[0]
    t0 = next(b['pose'][2] for b in mech['bodies'] if b['id'] == mech['driver_body'])
    mujoco.mj_forward(m, d)
    rows = []
    for i in range(f['steps'] + 1):
        viol = float(np.max(np.abs(d.efc_pos[:d.nefc]))) if d.nefc else 0.
        rows.append({'t': d.time, 'theta': t0 + float(d.qpos[qa]), 'omega': float(d.qvel[dof]),
                     'poses': {m.body(k).name: [float(d.xpos[k][0]), float(d.xpos[k][1])] for k in range(1, m.nbody)},
                     'violation_m': viol})
        if i == f['steps']:
            break
        for _ in range(n):
            d.qfrc_applied[dof] = f['motor_torque_nm']
            for ld in mech.get('loads', []):  # constant world-frame wrench at the COM: [Fx, Fy, Mz]
                fx, fy, mz = ld['wrench_com']
                d.xfrc_applied[m.body(ld['body']).id] = [fx, fy, 0., 0., 0., mz]
            mujoco.mj_step(m, d)
    print(json.dumps({'mujoco': mujoco.__version__, 'nq': m.nq, 'neq': m.neq, 'closures': closures, 'timestep_s': m.opt.timestep,
                      'rows': rows, 'max_violation_m': max(r['violation_m'] for r in rows), 'xml': xml}))


if __name__ == '__main__':
    main()
