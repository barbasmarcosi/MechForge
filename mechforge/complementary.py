"""E024: complementary tools in the optimization profile, each checked against an independent reference.

  pymoo     NSGA-II on the E014 stage design space, scored against an exhaustive native enumeration
  SALib     Sobol indices: Ishigami (known exact indices) and the native shaft deflection (exact
            indices of a product of independent power laws)
  OpenMDAO  minimum shaft diameter with analytic partials, against the closed form and the native
            shaft screen evaluated on both sides of the optimum
  NetworkX  joint-graph topology and Gruebler count, against the rank of the native constraint Jacobian
  control   PI speed loop on J s + b, against analytic poles and the analytic step response

Native evaluations happen here; the worker sees only tables, samples and numbers.
"""
import math

import numpy as np

from .backends import run_worker
from .shaft import evaluate as shaft_evaluate
from .stage import search as stage_search

TOLERANCES = {'pymoo_hypervolume_ratio_min': 0.99, 'ishigami_index_abs': 0.02, 'shaft_index_abs': 0.03,
              'native_closed_form_rel': 1e-12, 'openmdao_diameter_rel': 1e-6, 'check_partials_rel': 1e-8,
              'native_bracket_rel': 1e-5, 'control_pole_rel': 1e-9, 'control_step_abs': 1e-9}
ISHIGAMI = {'S1': [0.3139051827, 0.4424111947, 0.0], 'ST': [0.5575888053, 0.4424111947, 0.2436836226]}  # a=7, b=0.1
LIMITATIONS = [
    'The stage space is small enough to enumerate, so pymoo is scored here, not needed; the check shows the adapter '
    'and the scoring, for spaces that cannot be enumerated.',
    'Sobol indices are for the stated uniform input ranges, which are illustrative, not measured tolerances.',
    'The shaft model is the E013 static screen (centred load, nominal stress, no fatigue or stress concentration).',
    'Gruebler counts are topological; the native Jacobian rank is checked at the initial pose only.',
    'The PI loop uses illustrative inertia, damping and gains, with no motor, current loop, saturation or delay.']


def _check(spec):
    for k in ('stage', 'grid', 'pymoo', 'salib', 'openmdao', 'graphs', 'control', 'timeout_s'):
        if k not in spec:
            raise ValueError('complementary_checks spec needs ' + k)
    g = spec['grid']
    if len(g['modules_m']) * len(g['driven_teeth']) * len(g['diameters_m']) > 6000:
        raise ValueError('Stage enumeration budget exceeded')


def _stage_point(base, module, z, d):
    req = {**base, 'gear': {**base['gear'], 'modules_m': [module], 'driven_teeth': [z]}, 'diameters_m': [d]}
    row = stage_search(req)['candidates'][0]
    feasible = not row['failures']
    stress = max(s['peak_von_mises_pa'] for s in row['shafts']) if 'shafts' in row else None
    return row['gear']['center_distance_m'], stress, feasible, row['failures']


def _front(points):
    """Indices of the non-dominated points (minimisation, both objectives)."""
    order = sorted(range(len(points)), key=lambda i: (points[i][0], points[i][1]))
    out, best = [], math.inf
    for i in order:
        if points[i][1] < best:
            out.append(i); best = points[i][1]
    return out


def _hv2d(points, ref):
    pts = sorted(p for p in points if p[0] < ref[0] and p[1] < ref[1])
    area, best = 0., ref[1]
    for x, y in pts:
        if y < best:
            area += (ref[0] - x) * (best - y); best = y
    return area


def _pymoo(spec, jobs):
    g = spec['grid']; base = spec['stage']; shape = [len(g['modules_m']), len(g['driven_teeth']), len(g['diameters_m'])]
    table, feas = [], []
    for i, m in enumerate(g['modules_m']):
        for j, z in enumerate(g['driven_teeth']):
            for k, d in enumerate(g['diameters_m']):
                a, s, ok, fails = _stage_point(base, m, z, d)
                # Points rejected before the shafts are evaluated carry a placeholder stress; they are infeasible.
                table.append({'index': [i, j, k], 'objectives': [a, s if s is not None else 1e12], 'feasible': ok})
                if ok:
                    feas.append(([i, j, k], (a, s)))
    p = spec['pymoo']
    jobs.append({'kind': 'pymoo_table', 'shape': shape, 'table': table, 'seeds': p['seeds'], 'pop_size': p['pop_size'], 'n_gen': p['n_gen']})
    return {'shape': shape, 'table': table, 'feasible': feas}


def _score_pymoo(ctx, out, checks):
    feas = ctx['feasible']; pts = [f for _, f in feas]
    lo = [min(p[k] for p in pts) for k in (0, 1)]; hi = [max(p[k] for p in pts) for k in (0, 1)]
    norm = lambda p: tuple((p[k] - lo[k]) / (hi[k] - lo[k]) for k in (0, 1))
    ref = (1.1, 1.1); true = [pts[i] for i in _front(pts)]; hv_true = _hv2d([norm(p) for p in true], ref)
    by_index = {tuple(r['index']): r for r in ctx['table']}; true_set = {tuple(feas[i][0]) for i in _front(pts)}
    runs = []
    for r in out['runs']:
        got = [by_index[tuple(x)] for x in r['front_index']]
        all_feasible = all(x['feasible'] for x in got)
        hv = _hv2d([norm(x['objectives']) for x in got if x['feasible']], ref)
        hit = len(true_set & {tuple(x) for x in r['front_index']})
        ratio = hv / hv_true
        runs.append({'seed': r['seed'], 'returned': len(got), 'true_front_points_found': hit, 'hypervolume_ratio': ratio,
                     'unique_evaluations': r['unique_evaluations'], 'all_feasible': all_feasible})
        checks.append({'kind': 'pymoo', 'id': 'seed%d' % r['seed'], 'value': ratio, 'limit': TOLERANCES['pymoo_hypervolume_ratio_min'],
                       'passed': all_feasible and ratio >= TOLERANCES['pymoo_hypervolume_ratio_min']})
    return {'space_size': len(ctx['table']), 'feasible_points': len(feas), 'true_front_size': len(true),
            'true_front': [{'index': feas[i][0], 'center_distance_m': feas[i][1][0], 'peak_von_mises_pa': feas[i][1][1]} for i in _front(pts)],
            'normalisation': {'lower': lo, 'upper': hi, 'reference_point': ref}, 'runs': runs}


def _product_sobol(bounds, powers):
    def moment(a, b, p):
        return math.log(b / a) / (b - a) if p == -1 else (b ** (p + 1) - a ** (p + 1)) / ((p + 1) * (b - a))
    m = [moment(a, b, p) for (a, b), p in zip(bounds, powers)]; s = [moment(a, b, 2 * p) for (a, b), p in zip(bounds, powers)]
    V = math.prod(s) - math.prod(x * x for x in m)
    S1 = [math.prod(m[j] ** 2 for j in range(len(m)) if j != i) * (s[i] - m[i] ** 2) / V for i in range(len(m))]
    ST = [(s[i] - m[i] ** 2) * math.prod(s[j] for j in range(len(m)) if j != i) / V for i in range(len(m))]
    return S1, ST


def _shaft_request(ft, fr, r, L, E, d):
    t = ft * r
    return {'span_m': L, 'young_pa': E, 'rpm': 180., 'life_hours': 1e4, 'samples': 20,
            'radial_loads': [{'x_m': L / 2, 'force_n': [ft, fr]}],
            'torques': [{'x_m': 0., 'torque_nm': t}, {'x_m': L / 2, 'torque_nm': -t}]}


def search(spec):
    _check(spec)
    checks, jobs = [], []
    ctx = _pymoo(spec, jobs)
    winner = stage_search({**spec['stage'], 'diameters_m': spec['grid']['winner_diameters_m']})['winner']
    gear = winner['gear']; ft = gear['factored_tangential_force_n']; fr = gear['factored_radial_force_n']; r = gear['pitch_radius_m'][1]
    shaft = spec['stage']['shaft']['driven']; L = shaft['span_m']; E = shaft['young_pa']; d = winner['bore_m']
    sal = spec['salib']; rel = sal['relative_half_ranges']
    names = ['tangential_force_n', 'span_m', 'diameter_m', 'young_pa']; nominal = [ft, L, d, E]
    bounds = [[v * (1 - rel[n]), v * (1 + rel[n])] for n, v in zip(names, nominal)]
    jobs.append({'kind': 'salib_ishigami', 'n': sal['ishigami_n'], 'seed': sal['seed']})
    jobs.append({'kind': 'salib_sample', 'names': names, 'bounds': bounds, 'n': sal['n'], 'seed': sal['seed']})
    o = spec['openmdao']; alpha = math.atan2(fr, ft)
    jobs.append({'kind': 'openmdao_shaft', 'moment_nm': math.hypot(ft, fr) * L / 4, 'torque_nm': ft * r, 'force_n': math.hypot(ft, fr),
                 'span_m': L, 'young_pa': E, 'd0_m': o['d0_m'], 'd_lower_m': o['d_lower_m'], 'd_upper_m': o['d_upper_m'],
                 'max_stress_pa': shaft['limits']['max_von_mises_pa'], 'max_deflection_m': shaft['limits']['max_deflection_m']})
    from .planar import Mechanism
    native_mob = {}
    for name, g in spec['graphs'].items():
        jobs.append({'kind': 'graph_mobility', 'bodies': [b['id'] for b in g['bodies']], 'joints': g['joints']})
        m = Mechanism(g); theta = m.initial[m.index[m.driver] + 2]
        J = m.scaled(m.equations(m.initial, theta)[1])[:-1]
        sv = np.linalg.svd(J, compute_uv=False); rank = int(np.sum(sv > 1e-9 * sv[0]))
        native_mob[name] = {'coordinates': m.n, 'constraint_rows': J.shape[0], 'rank': rank, 'mobility': m.n - rank,
                            'smallest_kept_singular_value': float(sv[rank - 1]), 'largest_dropped': float(sv[rank]) if rank < len(sv) else 0.}
    c = spec['control']
    jobs.append({'kind': 'control_pi_speed', **c})

    first = run_worker('optimization', 'opt_tools.py', {'jobs': jobs}, spec['timeout_s'])
    record = {k: v for k, v in first.items() if k != 'output'}
    if first['status'] != 'executed':
        return {'schema_version': 1, 'worker': record, 'checks': [], 'limitations': LIMITATIONS,
                'summary': {'status': 'backend_' + first['status'], 'checks': 0, 'failed_checks': [], 'passed': False}}
    res = first['output']['results']; it = iter(res)

    pymoo_out = _score_pymoo(ctx, next(it), checks)

    ish = next(it)
    for key in ('S1', 'ST'):
        for i, (got, exact) in enumerate(zip(ish[key], ISHIGAMI[key])):
            checks.append({'kind': 'salib_ishigami', 'id': '%s_x%d' % (key, i + 1), 'value': got, 'exact': exact,
                           'error': abs(got - exact), 'limit': TOLERANCES['ishigami_index_abs'], 'passed': abs(got - exact) <= TOLERANCES['ishigami_index_abs']})
    sample = next(it); X = np.array(sample['X'])
    defl, stress, closed_err = [], [], 0.
    for ftx, Lx, dx, Ex in X.tolist():
        frx = ftx * math.tan(alpha); ev = shaft_evaluate(_shaft_request(ftx, frx, r, Lx, Ex, dx), dx)
        closed = 64 * math.hypot(ftx, frx) * Lx ** 3 / (48 * Ex * math.pi * dx ** 4)
        closed_err = max(closed_err, abs(ev['peak_deflection_m'] - closed) / closed)
        defl.append(ev['peak_deflection_m']); stress.append(ev['peak_von_mises_pa'])
    checks.append({'kind': 'salib_shaft', 'id': 'native_equals_closed_form', 'value': closed_err, 'limit': TOLERANCES['native_closed_form_rel'],
                   'passed': closed_err <= TOLERANCES['native_closed_form_rel']})
    second = run_worker('optimization', 'opt_tools.py', {'jobs': [{'kind': 'salib_analyze', 'problem': sample['problem'], 'seed': sal['seed'],
                                                                    'outputs': {'deflection': defl, 'von_mises': stress}}]}, spec['timeout_s'])
    record_analyze = {k: v for k, v in second.items() if k != 'output'}
    sobol = second['output']['results'][0] if second['status'] == 'executed' else None
    exact_S1, exact_ST = _product_sobol(bounds, [1, 3, -4, -1])
    if sobol:
        for key, exact in (('S1', exact_S1), ('ST', exact_ST)):
            for n, got, ex in zip(names, sobol['deflection'][key], exact):
                checks.append({'kind': 'salib_shaft', 'id': '%s_%s' % (key, n), 'value': got, 'exact': ex, 'error': abs(got - ex),
                               'limit': TOLERANCES['shaft_index_abs'], 'passed': abs(got - ex) <= TOLERANCES['shaft_index_abs']})
    else:
        checks.append({'kind': 'salib_shaft', 'id': 'analyze_executed', 'passed': False})

    om = next(it)
    smax = shaft['limits']['max_von_mises_pa']; ymax = shaft['limits']['max_deflection_m']
    M = math.hypot(ft, fr) * L / 4; T = ft * r; F = math.hypot(ft, fr)
    d_s = (16 * math.hypot(2 * M, math.sqrt(3) * T) / (math.pi * smax)) ** (1 / 3)
    d_y = (64 * F * L ** 3 / (48 * E * math.pi * ymax)) ** 0.25; d_closed = max(d_s, d_y)
    err = abs(om['d_opt_m'] - d_closed) / d_closed
    checks.append({'kind': 'openmdao', 'id': 'diameter_vs_closed_form', 'value': err, 'limit': TOLERANCES['openmdao_diameter_rel'],
                   'passed': om['driver_success'] and err <= TOLERANCES['openmdao_diameter_rel']})
    checks.append({'kind': 'openmdao', 'id': 'check_partials', 'value': om['check_partials_worst_rel_error_vs_complex_step'],
                   'limit': TOLERANCES['check_partials_rel'], 'passed': om['check_partials_worst_rel_error_vs_complex_step'] <= TOLERANCES['check_partials_rel']})
    bracket = {}
    for side, f in (('below', 1 - TOLERANCES['native_bracket_rel']), ('above', 1 + TOLERANCES['native_bracket_rel'])):
        dd = om['d_opt_m'] * f; ev = shaft_evaluate({**_shaft_request(ft, fr, r, L, E, dd), 'samples': shaft['samples']}, dd)
        bracket[side] = {'diameter_m': dd, 'peak_von_mises_pa': ev['peak_von_mises_pa'], 'peak_deflection_m': ev['peak_deflection_m'],
                         'within_limits': ev['peak_von_mises_pa'] <= smax and ev['peak_deflection_m'] <= ymax}
    checks.append({'kind': 'openmdao', 'id': 'native_brackets_optimum', 'passed': (not bracket['below']['within_limits']) and bracket['above']['within_limits']})

    graphs = {}
    for name in spec['graphs']:
        g = next(it); n = native_mob[name]
        ok = g['connected'] and not g['unreachable_from_ground'] and g['gruebler_mobility'] == n['mobility']
        graphs[name] = {'networkx': g, 'native': n}
        checks.append({'kind': 'networkx', 'id': name, 'value': g['gruebler_mobility'], 'native': n['mobility'], 'passed': ok})

    ctl = next(it); J, b, kp, ki = (c[k] for k in ('inertia_kg_m2', 'damping_n_m_s', 'kp_nm_s', 'ki_nm'))
    poles = sorted(np.roots([J, b + kp, ki]), key=lambda p: (p.real, p.imag))
    got = [complex(*p) for p in ctl['poles']]
    pole_err = max(float(abs(a - e) / abs(e)) for a, e in zip(got, poles)) if len(got) == len(poles) else math.inf
    t = np.array(ctl['t_s']); y = 1 + sum(((kp * p + ki) / (J * (p - q) * p) * np.exp(p * t)) for p, q in (poles, poles[::-1])).real
    step_err = float(np.max(np.abs(np.array(ctl['y']) - y)))
    checks.append({'kind': 'control', 'id': 'poles', 'value': pole_err, 'limit': TOLERANCES['control_pole_rel'], 'passed': pole_err <= TOLERANCES['control_pole_rel']})
    checks.append({'kind': 'control', 'id': 'step_response', 'value': step_err, 'limit': TOLERANCES['control_step_abs'], 'passed': step_err <= TOLERANCES['control_step_abs']})
    checks.append({'kind': 'control', 'id': 'dc_gain', 'value': ctl['dc_gain'], 'passed': abs(ctl['dc_gain'] - 1) <= 1e-12})

    for c in checks:
        c['passed'] = bool(c['passed'])
    failed = [c['kind'] + ':' + c['id'] for c in checks if not c['passed']]
    return {'schema_version': 1, 'versions': first['output']['versions'], 'worker': record, 'worker_analyze': record_analyze,
            'tolerances': TOLERANCES,
            'pymoo': pymoo_out,
            'salib': {'ishigami': {k: ish[k] for k in ('S1', 'S1_conf', 'ST', 'ST_conf', 'samples', 'max_abs_function_difference')},
                      'shaft': {'inputs': names, 'bounds': bounds, 'samples': len(X), 'native_closed_form_max_rel': closed_err,
                                'deflection_exact': {'S1': exact_S1, 'ST': exact_ST}, 'sobol': sobol}},
            'openmdao': {**om, 'closed_form': {'stress_limited_m': d_s, 'deflection_limited_m': d_y, 'd_m': d_closed}, 'native_bracket': bracket},
            'graphs': graphs,
            'control': {'poles_analytic': [[p.real, p.imag] for p in poles], 'poles_control': ctl['poles'], 'phase_margin_deg': ctl['phase_margin_deg'],
                        'max_step_error': step_err},
            'summary': {'status': 'checks_passed' if not failed else 'checks_failed', 'checks': len(checks), 'failed_checks': failed, 'passed': not failed},
            'checks': checks, 'limitations': LIMITATIONS}
