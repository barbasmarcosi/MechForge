"""Constrained continuous refinement of a discrete centered slider-crank winner."""
import time
from copy import deepcopy

import scipy
from scipy.optimize import minimize

from .ir import search as enumerate_grid


def search(spec):
    if (set(spec) != {'schema_version', 'grid', 'max_evaluations'}
            or type(spec['schema_version']) is not int or spec['schema_version'] != 1):
        raise ValueError('Expected refinement schema 1, grid and max_evaluations')
    grid = spec['grid']
    budget = spec['max_evaluations']
    if type(budget) is not int or not 3 <= budget <= 100:
        raise ValueError('COBYLA budget must be 3..100')
    if grid['schema_version'] != 2 or len(grid['requirement']['outputs']) != 1:
        raise ValueError('Refinement requires a single IR v2 output')
    if grid['samples_per_output_cycle'] > 180:
        raise ValueError('Reserve enough samples for a doubled-resolution check')
    start = time.perf_counter()
    baseline = enumerate_grid(grid)
    trials = []
    summary = {'status': baseline['summary']['status']}
    result = {
        'schema_version': 1, 'backend': {**baseline['backend'], 'scipy': scipy.__version__},
        'baseline': baseline, 'trials': trials, 'winner': None, 'summary': summary,
        'limitations': baseline['limitations'] + [
            'Only the grid stage, radius and guide orientation of the discrete winner are retained.',
            'Continuous refinement explores one length interval. Sampled loads can miss peaks.',
            'Nominal rod-eye pressure uses projected area. No pin-hole mass correction or fatigue model.']}

    def finish(status):
        summary.update(status=status, trials=len(trials), wall_s=time.perf_counter()-start)
        return result

    if summary['status'] != 'candidate_found':
        return finish(summary['status'])
    seed = baseline['winner']
    choice = seed['choice'][0]
    low, high = min(grid['options']['rod_m']), max(grid['options']['rod_m'])
    if not choice['radius_m'] < low < high:
        raise ValueError('Require a nondegenerate rod interval strictly above the winning radius')
    fixed = deepcopy(grid)
    requirement = fixed['requirement']
    output = requirement['outputs'][0]
    output['axis_options_rad'] = [choice['axis_rad']]
    ratio = choice['ratio']
    fixed['options'].update(radius_m=[choice['radius_m']], stage_ratios=[] if ratio == 1 else [ratio])
    torque = requirement['peak_torque_nm_max']
    if torque <= 0:
        raise ValueError('Refinement requires a positive torque limit')
    mass = seed['metrics']['moving_mass_kg']
    cache = {}

    def evaluate(x):
        # COBYLA may probe outside a bound. Never submit those designs to the solver.
        z = min(1., max(0., float(x[0])))
        if z not in cache:
            if len(trials) >= budget:
                raise RuntimeError('Optimizer exceeded trial budget')
            length = low + z*(high-low)
            fixed['options']['rod_m'] = [length]
            run = enumerate_grid(fixed)
            row = run['candidates'][0]
            trials.append({'rod_m': length, 'candidate': row, 'summary': run['summary']})
            if run['summary']['status'] == 'verification_failed':
                raise ArithmeticError('Independent verification failed')
            if row['failures'] and set(row['failures']) - {'peak_torque', output['id'] + ':bearing_pressure'}:
                cache[z] = (2., [-1., -1.])
            else:
                metrics = row['metrics']
                pressure = metrics['outputs'][output['id']]['bearing_pressure_pa']
                cache[z] = (metrics['moving_mass_kg']/mass,
                            [1 - metrics['peak_torque_nm']/torque, 1 - pressure/output['bearing_pressure_pa_max']])
        return cache[z]

    try:
        optimum = minimize(lambda x: evaluate(x)[0], [(choice['rod_m']-low)/(high-low)],
                           method='COBYLA', bounds=[(0., 1.)],
                           constraints={'type': 'ineq', 'fun': lambda x: evaluate(x)[1]},
                           options={'maxiter': budget, 'rhobeg': .25, 'tol': 1e-4, 'catol': 0.})
    except ArithmeticError as exc:
        result['error'] = str(exc)
        return finish('verification_failed')
    result['optimizer'] = dict(success=bool(optimum.success), message=str(optimum.message),
                               evaluations=int(optimum.nfev), normalized_position=optimum.x.tolist())
    valid = [t for t in trials if t['summary']['status'] == 'candidate_found']
    if not valid:
        return finish('no_improvement')
    best = min(valid, key=lambda t: t['candidate']['metrics']['moving_mass_kg'])
    fixed['options']['rod_m'] = [best['rod_m']]
    fixed['samples_per_output_cycle'] *= 2
    refined = result['refined'] = enumerate_grid(fixed)
    if refined['summary']['status'] != 'candidate_found':
        return finish('verification_failed' if refined['summary']['verification_failures'] else 'refinement_rejected')
    saving = mass - refined['winner']['metrics']['moving_mass_kg']
    summary['mass_saving_kg'] = saving
    if saving <= 0:
        return finish('no_improvement')
    result['winner'] = refined['winner']
    return finish('candidate_found')
