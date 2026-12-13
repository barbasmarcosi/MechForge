"""E039: pymoo NSGA-II inside a MechForge design search (task stage_moo).

E024 ran pymoo on a table that MechForge had filled in advance, which only scores the adapter.
Here pymoo runs in the optimization profile and asks for objectives while it searches: each
population it proposes is sent back over the worker's JSON-lines channel and evaluated natively
(the E014 stage screen: gear pair plus both shafts) only then, with a cache. The design space is a
grid of gear module x driven teeth x common bore; objectives are centre distance and the larger
shaft von Mises stress, both minimised, feasibility from the stage screen's own gates.

With 'reference': true the whole grid is also enumerated natively and each seed's front is scored
by its normalised hypervolume against the exact front; the limit is a spec input. Without it, the
result is the pymoo front and its evaluation count, unchecked.
"""
import math

from .backends import run_worker_loop
from .complementary import _front, _hv2d, _stage_point

KEYS = {'stage', 'grid', 'pymoo', 'reference', 'tolerances', 'timeout_s'}


def search(spec):
    if set(spec) != KEYS:
        raise ValueError('stage_moo spec: ' + ', '.join(sorted(KEYS)))
    g = spec['grid']; axes = [g['modules_m'], g['driven_teeth'], g['diameters_m']]
    if any(not a or len(set(a)) != len(a) for a in axes):
        raise ValueError('grid axes must be non-empty and distinct')
    size = math.prod(len(a) for a in axes)
    if size > 20000:
        raise ValueError('stage_moo grid budget exceeded')
    p = spec['pymoo']
    if not (1 <= len(p['seeds']) <= 10 and 4 <= p['pop_size'] <= 200 and 1 <= p['n_gen'] <= 200):
        raise ValueError('pymoo budget: 1..10 seeds, pop 4..200, 1..200 generations')
    base = spec['stage']; cache = {}; asked_by_seed = {}

    def point(idx):
        if idx not in cache:
            a, s, ok, fails = _stage_point(base, axes[0][idx[0]], axes[1][idx[1]], axes[2][idx[2]])
            # points rejected before the shafts are evaluated carry a placeholder stress; they are infeasible
            cache[idx] = {'index': list(idx), 'module_m': axes[0][idx[0]], 'driven_teeth': axes[1][idx[1]], 'bore_m': axes[2][idx[2]],
                          'objectives': [a, s if s is not None else 1e12], 'feasible': ok, 'failures': fails}
        return cache[idx]

    def answer(msg):
        rows = [point(tuple(int(v) for v in x)) for x in msg['X']]
        asked_by_seed.setdefault(msg['seed'], set()).update(tuple(r['index']) for r in rows)
        return {'F': [r['objectives'] for r in rows], 'G': [[0. if r['feasible'] else 1.] for r in rows]}

    job = {'shape': [len(a) for a in axes], 'seeds': p['seeds'], 'pop_size': p['pop_size'], 'n_gen': p['n_gen']}
    run = run_worker_loop('optimization', 'pymoo_loop.py', job, answer, spec['timeout_s'])
    limitations = ['Stage screen objectives only (centre distance, nominal shaft stress); no tooth strength, fatigue or '
                   'catalogue data. NSGA-II is a heuristic: without the reference enumeration nothing says its front is complete.']
    if run['status'] != 'executed':
        return {'schema_version': 1, 'backend': {}, 'worker_run': run, 'limitations': limitations,
                'summary': {'status': 'backend_' + run['status'], 'failed_checks': []}}
    out = run.pop('output'); checks = []
    runs = []
    for r in out['runs']:
        front = [point(tuple(x)) for x in r['front_index']]
        runs.append({'seed': r['seed'], 'asked': r['asked'], 'generations': r['generations'],
                     'distinct_points_evaluated': len(asked_by_seed.get(r['seed'], ())), 'front': front,
                     'all_front_feasible': all(x['feasible'] for x in front)})
    result = {'schema_version': 1, 'backend': out['backend'], 'worker_run': run, 'grid_size': size,
              'native_evaluations_during_search': len(cache), 'runs': runs, 'limitations': limitations}
    if spec['reference']:
        table = [point((i, j, k)) for i in range(len(axes[0])) for j in range(len(axes[1])) for k in range(len(axes[2]))]
        feas = [t for t in table if t['feasible']]; pts = [tuple(t['objectives']) for t in feas]
        lo = [min(q[k] for q in pts) for k in (0, 1)]; hi = [max(q[k] for q in pts) for k in (0, 1)]
        norm = lambda q: tuple((q[k] - lo[k]) / (hi[k] - lo[k]) for k in (0, 1))
        ref = (1.1, 1.1); true_idx = _front(pts); hv_true = _hv2d([norm(pts[i]) for i in true_idx], ref)
        true_set = {tuple(feas[i]['index']) for i in true_idx}
        for r in runs:
            hv = _hv2d([norm(x['objectives']) for x in r['front'] if x['feasible']], ref)
            r['hypervolume_ratio'] = hv / hv_true
            r['true_front_points_found'] = len(true_set & {tuple(x['index']) for x in r['front']})
            ok = r['all_front_feasible'] and r['hypervolume_ratio'] >= spec['tolerances']['hypervolume_ratio_min']
            checks.append({'check': 'seed%d:hypervolume_ratio' % r['seed'], 'value': r['hypervolume_ratio'],
                           'limit': spec['tolerances']['hypervolume_ratio_min'], 'passed': ok})
        result['reference'] = {'feasible_points': len(feas), 'true_front_size': len(true_idx),
                               'true_front': [feas[i] for i in true_idx], 'normalisation': {'lower': lo, 'upper': hi, 'reference_point': ref}}
    failed = [c['check'] for c in checks if not c['passed']]
    result['checks'] = checks
    result['summary'] = {'status': ('checks_passed' if not failed else 'checks_failed') if spec['reference'] else 'front_found',
                         'failed_checks': failed}
    return result
