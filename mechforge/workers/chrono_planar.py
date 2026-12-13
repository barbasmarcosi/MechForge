"""Project Chrono worker: rebuilds a MechForge planar graph as Chrono 3D entities.

Runs inside the `dynamics` profile (PyChrono from the projectchrono conda channel),
never imported by the core. Reads one JSON request on stdin, writes JSON on stdout.
Only the graph description (bodies, joints, loads, gravity), the driver inputs and
the initial generalized velocities cross the process boundary; the Chrono model owns
its own constraint equations, Jacobians, mass matrix and time integration.

Units SI. MechForge planar x/y map to Chrono X/Y; rotation is about +Z.
"""
import json
import math
import sys
import time


def _angle(body):
    ax = body.GetRot().GetAxisX()
    return math.atan2(ax.y, ax.x)


def build(spec, mode, chrono):
    """Translate the planar graph. Returns (system, bodies, links, shafts, driver)."""
    mech = spec['mechanism']
    sysm = chrono.ChSystemNSC()
    gx, gy = mech['gravity_m_s2']
    sysm.SetGravitationalAcceleration(chrono.ChVector3d(gx, gy, 0))
    ground = chrono.ChBody(); ground.SetFixed(True); sysm.AddBody(ground)
    bodies = {'ground': ground}
    for b in mech['bodies']:
        body = chrono.ChBody()
        x, y, t = b['pose']
        body.SetMass(b['mass_kg'])
        I = b['inertia_kg_m2']
        # Out-of-plane inertias are irrelevant under the planar mate; kept equal to Izz.
        body.SetInertiaXX(chrono.ChVector3d(I, I, I))
        body.SetPos(chrono.ChVector3d(x, y, 0))
        body.SetRot(chrono.QuatFromAngleZ(t))
        sysm.AddBody(body)
        bodies[b['id']] = body
    driver = mech['driver_body']
    links = []
    drive_joint = None
    if mode == 'prescribed_speed':
        for j in mech['joints']:
            if j['kind'] == 'revolute' and 'ground' in (j['a'], j['b']) and driver in (j['a'], j['b']):
                drive_joint = j; break
        if drive_joint is None:
            raise ValueError('prescribed_speed requires a revolute joint between ground and the driver body')

    def world_point(name, anchor):
        body = bodies[name]
        if name == 'ground':
            return chrono.ChVector3d(anchor[0], anchor[1], 0)
        return body.TransformPointLocalToParent(chrono.ChVector3d(anchor[0], anchor[1], 0))

    # Planar mate for every moving body: removes z, rx, ry exactly once (no redundancy).
    for b in mech['bodies']:
        if mode == 'prescribed_speed' and b['id'] == driver:
            continue  # the rotation motor already removes all five non-driven DOF
        mate = chrono.ChLinkMateGeneric(False, False, True, True, True, False)
        mate.Initialize(bodies[b['id']], ground, chrono.ChFramed(bodies[b['id']].GetPos(), chrono.QUNIT))
        sysm.AddLink(mate)
    shafts = {}
    for k, j in enumerate(mech['joints']):
        kind = j['kind']
        if kind == 'angle_ratio':
            for side in ('a', 'b'):
                name = j[side]
                if name == 'ground' or name in shafts:
                    continue
                shaft = chrono.ChShaft(); shaft.SetInertia(spec['shaft_inertia_kg_m2'])
                shaft.SetPos(_angle(bodies[name]))
                sysm.Add(shaft)
                link = chrono.ChShaftBodyRotation(); link.Initialize(shaft, bodies[name], chrono.ChVector3d(0, 0, 1))
                sysm.Add(link)
                shafts[name] = shaft
            if j['a'] == 'ground' or j['b'] == 'ground':
                raise ValueError('angle_ratio to ground is not supported by this adapter')
            gear = chrono.ChShaftsGear()
            gear.Initialize(shafts[j['a']], shafts[j['b']])
            gear.SetTransmissionRatio(j['ratio'])
            sysm.Add(gear)
            links.append((k, kind, gear))
            continue
        pa = world_point(j['a'], j['anchor_a_m'])
        pb = world_point(j['b'], j['anchor_b_m'])
        if kind == 'revolute':
            if j is drive_joint:
                motor = chrono.ChLinkMotorRotationSpeed()
                motor.Initialize(bodies[j['b']], bodies[j['a']], chrono.ChFramed(pa, chrono.QUNIT))
                sign = 1.0 if j['b'] == driver else -1.0
                motor.SetSpeedFunction(chrono.ChFunctionConst(sign * spec['omega_rad_s']))
                # Velocity-level motor: the drift-avoidance auxiliary angle is shifted by the
                # initial acceleration assembly. Driver angle drift is measured, not hidden.
                motor.AvoidAngleDrift(False)
                sysm.AddLink(motor)
                links.append((k, 'drive_motor', motor))
                continue
            mate = chrono.ChLinkMateGeneric(True, True, False, False, False, False)
            mate.Initialize(bodies[j['b']], bodies[j['a']], chrono.ChFramed(pa, chrono.QUNIT))
            sysm.AddLink(mate)
            links.append((k, kind, mate))
            continue
        if kind not in ('prismatic', 'point_on_line'):
            raise ValueError('Unsupported joint kind for Chrono adapter: ' + kind)
        ta = 0.0 if j['a'] == 'ground' else _angle(bodies[j['a']])
        ux, uy = j['axis_a']
        c, s = math.cos(ta), math.sin(ta)
        ang = math.atan2(s * ux + c * uy, c * ux - s * uy)
        rot = chrono.QuatFromAngleZ(ang)
        # Frame x-axis along the line; constrain the transverse (local y) offset,
        # plus relative z rotation for a prismatic joint. Frame 1 on body b, frame 2 on body a.
        mate = chrono.ChLinkMateGeneric(False, True, False, False, False, kind == 'prismatic')
        mate.Initialize(bodies[j['b']], bodies[j['a']], False, chrono.ChFramed(pb, rot), chrono.ChFramed(pa, rot))
        sysm.AddLink(mate)
        links.append((k, kind, mate))
    return sysm, bodies, links, shafts, driver


def snapshot(mech, bodies, chrono):
    q, v, a = [], [], []
    for b in mech['bodies']:
        body = bodies[b['id']]
        p, dp, ddp = body.GetPos(), body.GetPosDt(), body.GetPosDt2()
        q += [p.x, p.y, _angle(body)]
        v += [dp.x, dp.y, body.GetAngVelParent().z]
        a += [ddp.x, ddp.y, body.GetAngAccParent().z]
    return q, v, a


def reactions(mech, bodies, links, chrono):
    """Absolute in-plane force applied by each joint on its body b (MechForge sign convention)."""
    out = []
    for k, kind, link in links:
        if kind in ('angle_ratio',):
            out.append({'joint_index': k, 'kind': kind, 'torque_on_shaft2_nm': link.GetReaction2()})
            continue
        w = link.GetReaction1()  # wrench on body1 (= MechForge body b), in link frame 1
        frame = link.GetFrame1Abs()
        f = frame.TransformDirectionLocalToParent(w.force)
        tq = frame.TransformDirectionLocalToParent(w.torque)
        out.append({'joint_index': k, 'kind': kind, 'force_on_b_n': [f.x, f.y], 'torque_on_b_nm': tq.z})
    return out


def main():
    started = time.perf_counter()
    spec = json.loads(sys.stdin.read())
    import pychrono as chrono
    mode = spec['mode']
    if mode not in ('forward', 'prescribed_speed'):
        raise ValueError('mode must be forward or prescribed_speed')
    mech = spec['mechanism']
    sysm, bodies, links, shafts, driver = build(spec, mode, chrono)
    sysm.SetSolver(chrono.ChSolverSparseQR())
    # Initial generalized velocities are an input (consistent with the constraints).
    for i, b in enumerate(mech['bodies']):
        vx, vy, w = spec['initial_v'][3 * i:3 * i + 3]
        bodies[b['id']].SetPosDt(chrono.ChVector3d(vx, vy, 0))
        bodies[b['id']].SetAngVelParent(chrono.ChVector3d(0, 0, w))
    for name, shaft in shafts.items():
        shaft.SetPosDt(bodies[name].GetAngVelParent().z)
    # Constant COM wrenches and the driver torque use separate accumulators.
    loads = {}
    for load in mech.get('loads', []):
        body = bodies[load['body']]
        idx = loads.setdefault(load['body'], body.AddAccumulator())
        fx, fy, tz = load['wrench_com']
        body.AccumulateForce(idx, chrono.ChVector3d(fx, fy, 0), body.GetPos(), False)
        body.AccumulateTorque(idx, chrono.ChVector3d(0, 0, tz), False)
    drv = bodies[driver]
    if mode == 'forward':
        tidx = drv.AddAccumulator()
        drv.AccumulateTorque(tidx, chrono.ChVector3d(0, 0, spec['motor_torque_nm']), False)
        if spec['motor_damping_nms'] > 0:
            rsda = chrono.ChLinkRSDA()
            rsda.Initialize(drv, bodies['ground'], chrono.ChFramed(drv.GetPos(), chrono.QUNIT))
            rsda.SetSpringCoefficient(0.0)
            rsda.SetDampingCoefficient(spec['motor_damping_nms'])
            sysm.AddLink(rsda)
    # Ensure consistent accelerations/reactions at t=0 without moving positions.
    # Consistent initial accelerations. Chrono's ACCELERATION assembly analysis omits
    # velocity-dependent terms (verified on a pendulum: no centripetal acceleration) and
    # perturbs velocities, so instead take one tiny implicit Euler probe step, keep the
    # accelerations it produced and restore the declared initial positions/velocities.
    def set_state():
        for i, b in enumerate(mech['bodies']):
            x, y, t = b['pose']; vx, vy, w = spec['initial_v'][3 * i:3 * i + 3]
            body = bodies[b['id']]
            body.SetPos(chrono.ChVector3d(x, y, 0)); body.SetRot(chrono.QuatFromAngleZ(t))
            body.SetPosDt(chrono.ChVector3d(vx, vy, 0)); body.SetAngVelParent(chrono.ChVector3d(0, 0, w))
        for name, shaft in shafts.items():
            shaft.SetPos(_angle(bodies[name])); shaft.SetPosDt(bodies[name].GetAngVelParent().z)
    probe = spec['initial_probe_step_s']
    sysm.SetTimestepperType(chrono.ChTimestepper.Type_EULER_IMPLICIT_LINEARIZED)
    sysm.DoStepDynamics(probe)
    probe_acc = [(bodies[b['id']].GetPosDt2().x, bodies[b['id']].GetPosDt2().y, bodies[b['id']].GetAngAccParent().z)
                 for b in mech['bodies']]
    set_state()
    for b, (ax, ay, al) in zip(mech['bodies'], probe_acc):
        bodies[b['id']].SetPosDt2(chrono.ChVector3d(ax, ay, 0)); bodies[b['id']].SetAngAccParent(chrono.ChVector3d(0, 0, al))
    sysm.SetChTime(0.0)
    sysm.SetTimestepperType(chrono.ChTimestepper.Type_HHT)
    stepper = chrono.CastToChTimestepperHHT(sysm.GetTimestepper())
    stepper.SetAlpha(spec['hht_alpha'])
    stepper.SetMaxIters(spec['newton_max_iters'])
    stepper.SetAbsTolerances(spec['newton_abs_tol'])
    stepper.SetRelTolerance(spec['newton_rel_tol'])
    stepper.SetStepControl(spec['step_control'])
    dt, steps, sub = spec['dt_s'], spec['steps'], spec['substeps']
    h = dt / sub
    rows = []; work = 0.0
    def power():
        if mode == 'forward':
            w = drv.GetAngVelParent().z
            return (spec['motor_torque_nm'] - spec['motor_damping_nms'] * w) * w
        return 0.0
    def potential():
        e = 0.0
        for b in mech['bodies']:
            body = bodies[b['id']]; p = body.GetPos()
            e -= b['mass_kg'] * (gx * p.x + gy * p.y)
        for load in mech.get('loads', []):
            body = bodies[load['body']]; p = body.GetPos(); fx, fy, tz = load['wrench_com']
            e -= fx * p.x + fy * p.y + tz * _unwrapped[load['body']]
        return e
    gx, gy = mech['gravity_m_s2']
    _unwrapped = {b['id']: b['pose'][2] for b in mech['bodies']}
    _prev = dict(_unwrapped)
    def unwrap():
        for b in mech['bodies']:
            raw = _angle(bodies[b['id']])
            d = (raw - _prev[b['id']] + math.pi) % (2 * math.pi) - math.pi
            _unwrapped[b['id']] += d; _prev[b['id']] = raw
    def kinetic():
        e = 0.0
        for b in mech['bodies']:
            body = bodies[b['id']]; v = body.GetPosDt(); w = body.GetAngVelParent()
            e += .5 * b['mass_kg'] * (v.x ** 2 + v.y ** 2) + .5 * b['inertia_kg_m2'] * w.z ** 2
        for shaft in shafts.values():
            e += .5 * shaft.GetInertia() * shaft.GetPosDt() ** 2
        return e
    def record(t):
        q, v, a = snapshot(mech, bodies, chrono)
        for i, b in enumerate(mech['bodies']):
            q[3 * i + 2] = _unwrapped[b['id']]
        row = {'time_s': t, 'q': q, 'v': v, 'a': a, 'motor_net_work_j': work,
               'kinetic_j': kinetic(), 'potential_j': potential(),
               'constraint_violation_inf': max([abs(x) for x in _violation()] or [0.0]),
               'reactions': reactions(mech, bodies, links, chrono)}
        if mode == 'prescribed_speed':
            motor = [l for _, kind, l in links if kind == 'drive_motor'][0]
            row['motor_torque_nm'] = motor.GetMotorTorque()
        rows.append(row)
    def _violation():
        out = []
        for _, kind, link in links:
            if hasattr(link, 'GetConstraintViolation'):
                c = link.GetConstraintViolation()
                if hasattr(c, 'Size'):
                    out.extend(c[i] for i in range(c.Size()))
                else:
                    out.append(float(c))
        return out
    record(0.0)
    for k in range(steps):
        for _ in range(sub):
            p0 = power()
            sysm.DoStepDynamics(h)
            unwrap()
            work += .5 * (p0 + power()) * h
        record((k + 1) * dt)
    import numpy  # only for version reporting
    print(json.dumps({'backend': {'pychrono': chrono.__version__ if hasattr(chrono, '__version__') else None,
                                  'chrono_version_macro': getattr(chrono, 'CHRONO_VERSION', None),
                                  'numpy': numpy.__version__, 'python': sys.version.split()[0]},
                      'model': {'bodies': len(mech['bodies']), 'links': len(links), 'shafts': len(shafts),
                                'bilateral_constraints': sysm.GetNumConstraintsBilateral(),
                                'solver': 'ChSolverSparseQR', 'timestepper': 'HHT',
                                'hht_alpha': spec['hht_alpha'], 'substep_s': h},
                      'rows': rows, 'wall_time_s': time.perf_counter() - started}))


if __name__ == '__main__':
    main()
