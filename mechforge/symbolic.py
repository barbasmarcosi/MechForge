"""E023: independent symbolic cross-check of the native planar dynamics with SymPy Mechanics and PyDy.

The native solver (planar.py, forward.py) works in absolute body coordinates with every joint as a
constraint row and reduces to one degree of freedom numerically. Here each example family is
written by hand in reduced coordinates (crank angle plus the fewest dependent coordinates), the
equations of motion come from Kane's method in sympy.physics.mechanics, and nothing from
planar.py is imported. Only the numbers (masses, inertias, joint anchors, loads) are read from the
same mechanism JSON.

Checks per case:
- forward cases: at every native RK4 sample, the native coordinates satisfy the symbolic
  configuration constraints; the symbolic dependent speeds match the native body velocities; the
  symbolic crank acceleration matches the native one; kinetic energy matches.
- prescribed-speed cases: the crank torque that gives zero crank acceleration at constant speed
  matches the native inverse-dynamics driver torque.
- PyDy: for the unconstrained families (rotor, pendulum, geared yoke), pydy.system.System
  integrates the symbolic equations with scipy's LSODA and the trajectory is compared with the
  native RK4 samples.
Tolerances are fixed in TOLERANCES before any comparison is run.
"""
import math

import numpy as np

TOLERANCES = {'constraint_scaled_per_joint': 1e-11, 'speed_abs': 1e-10, 'alpha_rel_peak': 1e-8, 'kinetic_rel_peak': 1e-10,
              'torque_rel_peak': 1e-8, 'trajectory_angle_rad': 1e-8, 'trajectory_rate_rad_s': 1e-7}


def _mx(a, b):
    """max that never lets a NaN slip through as a pass."""
    return math.inf if not math.isfinite(b) else max(a, b)


def constraint_limit(mech):
    # native position solve stops at 1e-11 per scaled constraint row (length_scale_m for lengths);
    # a symbolic loop closure adds up at most one row per joint
    return len(mech['joints']) * TOLERANCES['constraint_scaled_per_joint'] * mech['length_scale_m']


def _versions():
    import sympy
    out = {'sympy': sympy.__version__, 'numpy': np.__version__}
    try:
        import pydy
        out['pydy'] = pydy.__version__
    except ImportError:
        out['pydy'] = None
    return out


def family(mech):
    ids = {b['id'] for b in mech['bodies']}
    for name, want in (('single_body', {'crank'}), ('slider_crank', {'crank', 'rod', 'slider'}),
                       ('fourbar', {'crank', 'coupler', 'rocker'}), ('geared_yoke', {'crank', 'driven', 'slider'}),
                       ('scotch_yoke', {'crank', 'slider'})):
        if ids == want:
            return name
    raise ValueError('no hand-written symbolic model for bodies ' + ', '.join(sorted(ids)))


def build(mech):
    """Kane's equations for one example family. Returns the model and how to map native poses to it."""
    import sympy as sm
    import sympy.physics.mechanics as me
    fam = family(mech)
    B = {b['id']: b for b in mech['bodies']}
    J = {(j['a'], j['b']): j for j in mech['joints']}
    N = me.ReferenceFrame('N'); O = me.Point('O'); O.set_vel(N, 0)
    gx, gy = (sm.Float(v) for v in mech['gravity_m_s2'])
    tau, damp = sm.symbols('tau c_d')

    def R(t, v):  # body-frame anchor rotated into N, as a vector
        return (sm.cos(t) * v[0] - sm.sin(t) * v[1]) * N.x + (sm.sin(t) * v[0] + sm.cos(t) * v[1]) * N.y

    def vec(xy):
        return sm.Float(xy[0]) * N.x + sm.Float(xy[1]) * N.y

    def neg(v):
        return [-v[0], -v[1]]

    if fam == 'single_body':
        q1 = me.dynamicsymbols('q1'); u1 = me.dynamicsymbols('u1'); qs, us, qd, ud = [q1], [u1], [], []
        j = J[('ground', 'crank')]
        com = {'crank': vec(j['anchor_a_m']) + R(q1, neg(j['anchor_b_m']))}; ang = {'crank': q1}; cons = []
        native = {'crank': ('x', 'y', 'q1')}
    elif fam == 'fourbar':
        q1, q2, q3 = me.dynamicsymbols('q1 q2 q3'); u1, u2, u3 = me.dynamicsymbols('u1 u2 u3')
        qs, us, qd, ud = [q1], [u1], [q2, q3], [u2, u3]
        gc, cc, cr, gr = J[('ground', 'crank')], J[('crank', 'coupler')], J[('coupler', 'rocker')], J[('ground', 'rocker')]
        c_com = vec(gc['anchor_a_m']) + R(q1, neg(gc['anchor_b_m']))
        A = c_com + R(q1, cc['anchor_a_m'])
        p_com = A + R(q2, neg(cc['anchor_b_m']))
        r_com = vec(gr['anchor_a_m']) + R(q3, neg(gr['anchor_b_m']))
        gap = (p_com + R(q2, cr['anchor_a_m'])) - (r_com + R(q3, cr['anchor_b_m']))
        cons = [gap.dot(N.x), gap.dot(N.y)]
        com = {'crank': c_com, 'coupler': p_com, 'rocker': r_com}; ang = {'crank': q1, 'coupler': q2, 'rocker': q3}
        native = {'crank': 'q1', 'coupler': 'q2', 'rocker': 'q3'}
    elif fam == 'slider_crank':
        q1, q2, q3 = me.dynamicsymbols('q1 q2 q3'); u1, u2, u3 = me.dynamicsymbols('u1 u2 u3')
        qs, us, qd, ud = [q1], [u1], [q2, q3], [u2, u3]
        gc, cr, rs, gs = J[('ground', 'crank')], J[('crank', 'rod')], J[('rod', 'slider')], J[('ground', 'slider')]
        if gs['kind'] != 'prismatic' or gs['axis_a'] != [1, 0] or gs['relative_angle_rad'] != 0:
            raise ValueError('slider_crank model assumes a slider on the ground x axis')
        c_com = vec(gc['anchor_a_m']) + R(q1, neg(gc['anchor_b_m']))
        r_com = c_com + R(q1, cr['anchor_a_m']) + R(q2, neg(cr['anchor_b_m']))
        s_com = (q3 + gs['anchor_a_m'][0] - gs['anchor_b_m'][0]) * N.x + sm.Float(gs['anchor_a_m'][1] - gs['anchor_b_m'][1]) * N.y
        gap = (r_com + R(q2, rs['anchor_a_m'])) - (s_com + vec(rs['anchor_b_m']))
        cons = [gap.dot(N.x), gap.dot(N.y)]
        com = {'crank': c_com, 'rod': r_com, 'slider': s_com}; ang = {'crank': q1, 'rod': q2, 'slider': sm.S(0)}
        native = {'crank': 'q1', 'rod': 'q2', 'slider': 'q3'}
    else:  # scotch / geared yoke: yoke angle and slider position follow from the crank angle in closed form
        q1 = me.dynamicsymbols('q1'); u1 = me.dynamicsymbols('u1'); qs, us, qd, ud = [q1], [u1], [], []
        yoke = 'driven' if fam == 'geared_yoke' else 'crank'
        gyk = J[('ground', yoke)]; pl = J[('slider', yoke)]; gs = J[('ground', 'slider')]
        if pl['kind'] != 'point_on_line' or pl['axis_a'] != [0, 1] or gs['axis_a'] != [1, 0] or gs['relative_angle_rad'] != 0:
            raise ValueError('yoke model assumes a vertical slot on a slider moving along ground x')
        th_y = q1
        com = {}; ang = {'slider': sm.S(0)}
        if fam == 'geared_yoke':
            gc = J[('ground', 'crank')]; ar = J[('crank', 'driven')]
            th_y = ar['ratio'] * q1 + ar['offset_rad']
            com['crank'] = vec(gc['anchor_a_m']) + R(q1, neg(gc['anchor_b_m'])); ang['crank'] = q1
        y_com = vec(gyk['anchor_a_m']) + R(th_y, neg(gyk['anchor_b_m']))
        pin = y_com + R(th_y, pl['anchor_b_m'])
        com[yoke] = y_com; ang[yoke] = th_y
        com['slider'] = (pin.dot(N.x) - pl['anchor_a_m'][0]) * N.x + sm.Float(gs['anchor_a_m'][1] - gs['anchor_b_m'][1]) * N.y
        cons = []; native = {'crank': 'q1'}
    qall, uall = qs + qd, us + ud
    sub_u = {sm.diff(q, me.dynamicsymbols._t): u for q, u in zip(qall, uall)}
    bodies, loads, frames = [], [], {}
    for bid, b in B.items():
        F = N.orientnew('F_' + bid, 'Axis', [ang[bid], N.z]); frames[bid] = F
        P = me.Point('P_' + bid); P.set_pos(O, com[bid]); P.set_vel(N, com[bid].dt(N).subs(sub_u))
        F.set_ang_vel(N, sm.diff(ang[bid], me.dynamicsymbols._t).subs(sub_u) * N.z)
        I = me.inertia(F, 0, 0, b['inertia_kg_m2'])
        bodies.append(me.RigidBody('B_' + bid, P, F, b['mass_kg'], (I, P)))
        loads.append((P, b['mass_kg'] * (gx * N.x + gy * N.y)))
    for ld in mech.get('loads', []):
        P = next(x.masscenter for x in bodies if x.name == 'B_' + ld['body'])
        fx, fy, mz = ld['wrench_com']
        loads += [(P, fx * N.x + fy * N.y), (frames[ld['body']], mz * N.z)]
    loads.append((frames[mech['driver_body']], (tau - damp * us[0]) * N.z))
    kd = [sm.diff(q, me.dynamicsymbols._t) - u for q, u in zip(qall, uall)]
    # Kane's equations in all coordinates; the loop-closure constraints are imposed with Lagrange
    # multipliers at evaluation time. Eliminating dependent speeds symbolically (KanesMethod with
    # u_dependent) divides by sin(rod angle) for the slider-crank, which is 0/0 at its start pose.
    kane = me.KanesMethod(N, q_ind=qall, u_ind=uall, kd_eqs=kd)
    kane.kanes_equations(bodies, loads)
    return {'family': fam, 'kane': kane, 'q': qall, 'u': uall, 'cons': cons, 'tau': tau, 'damp': damp,
            'bodies': bodies, 'N': N, 'native': native, 'com': com, 'ang': ang}


def numeric(model):
    """Lambdified callables: constraint residuals, dependent speeds, accelerations, kinetic energy."""
    import sympy as sm
    import sympy.physics.mechanics as me
    q, u = model['q'], model['u']; kane = model['kane']; N = model['N']
    syms_q = sm.symbols('Q0:%d' % len(q)); syms_u = sm.symbols('U0:%d' % len(u))
    sub = dict(zip(q, syms_q)); sub.update(zip(u, syms_u))
    args = list(syms_q) + list(syms_u) + [model['tau'], model['damp']]
    M = kane.mass_matrix.subs(sub); f = kane.forcing.subs(sub)
    out = {'n_dep': len(q) - 1, 'mf': sm.lambdify(args, (M, f), 'numpy')}
    if model['cons']:
        Phi = sm.Matrix(model['cons']).subs(sub); Jq = Phi.jacobian(sm.Matrix(syms_q))
        gamma = -(Jq * sm.Matrix(syms_u)).jacobian(sm.Matrix(syms_q)) * sm.Matrix(syms_u)  # Jq*udot = gamma
        out['cons'] = sm.lambdify(syms_q, Phi, 'numpy'); out['jac'] = sm.lambdify(syms_q, Jq, 'numpy')
        out['gamma'] = sm.lambdify(list(syms_q) + list(syms_u), gamma, 'numpy')
    else:
        out['cons'] = lambda *a: np.zeros(1)
    ke = sum(b.kinetic_energy(N) for b in model['bodies'])
    out['ke'] = sm.lambdify(list(syms_q) + list(syms_u), sm.sympify(ke).subs(sub), 'numpy')
    return out


def _state(model, mech, row):
    """Map a native row (absolute body poses) to reduced coordinates; dependent speeds from the model."""
    ids = [b['id'] for b in mech['bodies']]; qn = row['q']; pose = {bid: qn[3 * i:3 * i + 3] for i, bid in enumerate(ids)}
    fam = model['family']
    if fam == 'fourbar':
        return [pose['crank'][2], pose['coupler'][2], pose['rocker'][2]]
    if fam == 'slider_crank':
        gs = next(j for j in mech['joints'] if j['a'] == 'ground' and j['b'] == 'slider')
        return [pose['crank'][2], pose['rod'][2], pose['slider'][0] - gs['anchor_a_m'][0] + gs['anchor_b_m'][0]]
    return [pose['crank'][2]]


def _native_dep_speeds(model, mech, row):
    ids = [b['id'] for b in mech['bodies']]; v = row['v']; vel = {bid: v[3 * i:3 * i + 3] for i, bid in enumerate(ids)}
    if model['family'] == 'fourbar':
        return [vel['coupler'][2], vel['rocker'][2]]
    if model['family'] == 'slider_crank':
        return [vel['rod'][2], vel['slider'][0]]
    return []


def _dep_speeds(fn, qv, w):
    """Dependent speeds from the symbolic constraint Jacobian: Jq u = 0 with u[0] = w."""
    if 'jac' not in fn:
        return []
    Jq = np.array(fn['jac'](*qv), float)
    return list(np.linalg.solve(Jq[:, 1:], -Jq[:, 0] * w))


def _eval(fn, model, qv, uv, tau, damp):
    """Crank acceleration from [M Jq^T; Jq 0] [udot; lam] = [f; gamma]."""
    M, f = fn['mf'](*qv, *uv, tau, damp)
    M = np.array(M, float); f = np.array(f, float).ravel()
    if 'jac' in fn:
        Jq = np.array(fn['jac'](*qv), float); g = np.array(fn['gamma'](*qv, *uv), float).ravel(); m = len(g)
        K = np.block([[M, Jq.T], [Jq, np.zeros((m, m))]]); f = np.concatenate([f, g]); M = K
    a = float(np.linalg.solve(M, f)[0])
    if not math.isfinite(a):
        raise ValueError('non-finite symbolic acceleration')
    return a


def check_forward(mech, fwd, rows, model=None, fn=None):
    model = model or build(mech); fn = fn or numeric(model); tol = TOLERANCES; checks = []
    peak_a = max(abs(r['alpha_rad_s2']) for r in rows); errs = {'constraint_m': 0., 'speed_abs': 0., 'alpha': 0., 'kinetic': 0.}
    masses = np.array([v for b in mech['bodies'] for v in (b['mass_kg'], b['mass_kg'], b['inertia_kg_m2'])])
    ke_peak = 0.
    for r in rows:
        qv = _state(model, mech, r); w = r['omega_rad_s']
        errs['constraint_m'] = _mx(errs['constraint_m'], float(np.max(np.abs(np.ravel(fn['cons'](*qv))))))
        dep = _dep_speeds(fn, qv, w)
        for a, b in zip(dep, _native_dep_speeds(model, mech, r)):
            errs['speed_abs'] = _mx(errs['speed_abs'], abs(a - b))
        uv = [w] + dep
        alpha = _eval(fn, model, qv, uv, r['applied_torque_nm'] + fwd['motor_damping_nms'] * w, fwd['motor_damping_nms'])
        errs['alpha'] = _mx(errs['alpha'], abs(alpha - r['alpha_rad_s2']))
        v = np.array(r['v']); ke_n = .5 * float((masses * v) @ v); ke_s = float(fn['ke'](*qv, *uv)); ke_peak = max(ke_peak, ke_n)
        errs['kinetic'] = _mx(errs['kinetic'], abs(ke_s - ke_n))
    checks.append(('constraint_residual_m', errs['constraint_m'], constraint_limit(mech)))
    if model['cons']:
        checks.append(('dependent_speed_error', errs['speed_abs'], tol['speed_abs']))
    checks.append(('crank_alpha_error_rad_s2', errs['alpha'], tol['alpha_rel_peak'] * max(1., peak_a)))
    checks.append(('kinetic_energy_error_j', errs['kinetic'], tol['kinetic_rel_peak'] * max(1e-6, ke_peak)))
    return [{'check': n, 'value': v, 'limit': l, 'passed': bool(v <= l)} for n, v, l in checks]


def check_prescribed(mech, rpm, rows, model=None, fn=None):
    model = model or build(mech); fn = fn or numeric(model)
    w = rpm * 2 * math.pi / 60; peak = max(abs(r['driver_torque_nm']) for r in rows); err = 0.; cerr = 0.
    for r in rows:
        qv = _state(model, mech, r)
        cerr = _mx(cerr, float(np.max(np.abs(np.ravel(fn['cons'](*qv))))))
        dep = _dep_speeds(fn, qv, w)
        a0 = _eval(fn, model, qv, [w] + dep, 0., 0.); a1 = _eval(fn, model, qv, [w] + dep, 1., 0.)
        err = _mx(err, abs(-a0 / (a1 - a0) - r['driver_torque_nm']))
    lim = TOLERANCES['torque_rel_peak'] * max(1e-3, peak)
    return [{'check': 'constraint_residual_m', 'value': cerr, 'limit': constraint_limit(mech), 'passed': cerr <= constraint_limit(mech)},
            {'check': 'driver_torque_error_nm', 'value': err, 'limit': lim, 'passed': bool(err <= lim)}]


def pydy_trajectory(mech, fwd, rows, refined_rows, model=None):
    """Integrate the symbolic equations with PyDy (LSODA, rtol = atol = 1e-12) for an unconstrained family.

    The gate compares with the native RK4 run at a tenth of the step (refined_rows, sampled at the
    same times), so the native method's truncation error does not hide or fake an equation error;
    the difference to the native run at its own step is reported as that run's truncation error.
    """
    from pydy.system import System
    model = model or build(mech)
    if model['cons']:
        return None
    times = np.array([r['time_s'] for r in rows])
    sys_ = System(model['kane'], constants={model['tau']: fwd['motor_torque_nm'], model['damp']: fwd['motor_damping_nms']},
                  initial_conditions={model['q'][0]: rows[0]['theta_rad'], model['u'][0]: fwd['initial_omega_rad_s']},
                  times=times)
    sys_.generate_ode_function(generator='lambdify')
    traj = sys_.integrate(rtol=1e-12, atol=1e-12)
    th, om = traj[:, 0], traj[:, 1]; t = TOLERANCES; out = []
    for label, rr in (('refined', refined_rows), ('native_step', rows)):
        e_th = float(np.max(np.abs(th - np.array([r['theta_rad'] for r in rr]))))
        e_om = float(np.max(np.abs(om - np.array([r['omega_rad_s'] for r in rr]))))
        if label == 'refined':
            out += [{'check': 'pydy_vs_native_dt10_angle_error_rad', 'value': e_th, 'limit': t['trajectory_angle_rad'], 'passed': e_th <= t['trajectory_angle_rad']},
                    {'check': 'pydy_vs_native_dt10_rate_error_rad_s', 'value': e_om, 'limit': t['trajectory_rate_rad_s'], 'passed': e_om <= t['trajectory_rate_rad_s']}]
        else:
            out.append({'report': 'native_rk4_step_error_vs_pydy', 'angle_rad': e_th, 'rate_rad_s': e_om})
    return out


def search(spec):
    """Run task symbolic_crosscheck: native solver vs hand-written SymPy Mechanics models (and PyDy)."""
    from .forward import simulate
    from .planar import Mechanism
    if set(spec) != {'cases', 'trajectory_refinement'} or type(spec['trajectory_refinement']) is not int or not 2 <= spec['trajectory_refinement'] <= 100:
        raise ValueError('symbolic_crosscheck spec: cases, trajectory_refinement (int 2..100)')
    results, checks = [], []
    for case in spec['cases']:
        cid = case['id']
        if case['mode'] == 'forward':
            f = case['forward']; mech = f['mechanism']; model = build(mech); fn = numeric(model)
            rows = simulate(f)['rows']; k = spec['trajectory_refinement']
            ch = check_forward(mech, f, rows, model, fn)
            refined = simulate(dict(f, dt_s=f['dt_s'] / k, steps=f['steps'] * k))['rows'][::k]
            pyd = pydy_trajectory(mech, f, rows, refined, model) or []
            ch += [c for c in pyd if 'check' in c]; reports = [c for c in pyd if 'report' in c]
            samples = len(rows)
        elif case['mode'] == 'prescribed_speed':
            mech = case['mechanism']; model = build(mech); fn = numeric(model)
            rows = Mechanism(mech).simulate(case['rpm'], case['samples'])['rows']
            ch = check_prescribed(mech, case['rpm'], rows, model, fn); reports = []; samples = len(rows)
        else:
            raise ValueError('mode must be forward or prescribed_speed')
        for c in ch:
            checks.append({**c, 'check': cid + ':' + c['check']})
        results.append({'id': cid, 'mode': case['mode'], 'family': model['family'], 'native_samples': samples,
                        'coordinates': [str(q) for q in model['q']], 'constraints': len(model['cons']),
                        'checks': ch, 'reports': reports})
    failed = [c['check'] for c in checks if not c['passed']]
    return {'schema_version': 1, 'backend': _versions(), 'tolerances': TOLERANCES, 'cases': results, 'checks': checks,
            'summary': {'status': 'checks_passed' if not failed else 'checks_failed', 'failed_checks': failed},
            'limitations': ['Checks the native equations of motion and inverse dynamics against independently written '
                            'reduced-coordinate models of the example families only (rotor, pendulum, slider-crank, '
                            'four-bar, scotch yoke, geared yoke); a new mechanism family needs its own hand-written model.',
                            'Instantaneous checks use the native states; they verify the equations, not the integrator. '
                            'The PyDy trajectory check covers the unconstrained families only.']}
