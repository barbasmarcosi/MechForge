"""E019: STEP -> Gmsh -> CalculiX solid FEM checks against closed-form beam and shaft results.

Pipeline per case: the cad profile writes a STEP solid (CadQuery, mm); the structural profile
imports it into Gmsh (scaled to m), meshes quadratic tetrahedra (C3D10), applies consistent
surface loads, solves with CalculiX and returns displacements and nodal stresses. MechForge
reduces those to beam quantities and compares them with independent closed forms:
- cantilever / simply supported deflection: Euler-Bernoulli plus Timoshenko shear term with
  Cowper's shear coefficient (rectangle 10(1+nu)/(12+11nu), circle 6(1+nu)/(7+6nu));
- bending stress M*c/I at mid-span from a linear least-squares fit of sigma_xx over the band of
  nodes around x = L/2 (beam theory: sigma_xx linear in the section);
- torsion: twist T*L/(G*J) from a rigid-rotation fit of the loaded end face, surface shear T*R/J
  from a linear fit of tau_xz at mid-span; combined: von Mises sqrt(sigma^2 + 3 tau^2) at the top fibre.
- simply supported point load (E037): the load is spread over an internal cross-section at x = a
  (the solid is cut there); deflection and bending stress are compared at a section between the
  support and the load, and the deflection under the load is reported (local load introduction);
Equilibrium (constraint reactions vs applied load) and mesh convergence (finest two meshes) are
gated as well. Tolerances are inputs, fixed before the runs in mechforge/fem_examples.py.
The native Euler-Bernoulli beam FEM (beam_fem.py) is run for the beam cases and reported, not gated.
"""
import math

import numpy as np

from .backends import run_worker
from .beam_fem import solve as beam_solve

ANALYSES = {'cantilever_tip_force', 'simply_supported_uniform', 'cantilever_torque', 'cantilever_force_and_torque',
            'simply_supported_point_load'}


def _section(case, nu):
    if case['section'] == 'rect':
        b, h = case['width_m'], case['height_m']
        return {'A': b * h, 'I': b * h ** 3 / 12, 'c': h / 2, 'kappa': 10 * (1 + nu) / (12 + 11 * nu), 'J': None}
    d = case['diameter_m']
    return {'A': math.pi * d * d / 4, 'I': math.pi * d ** 4 / 64, 'c': d / 2,
            'kappa': 6 * (1 + nu) / (7 + 6 * nu), 'J': math.pi * d ** 4 / 32}


def references(case, mat):
    E, nu = mat['young_pa'], mat['poisson']; G = E / (2 * (1 + nu)); s = _section(case, nu); L = case['length_m']
    P = case.get('force_n', 0.); T = case.get('torque_nm', 0.); ref = {}
    if case['analysis'] in ('cantilever_tip_force', 'cantilever_force_and_torque'):
        ref['tip_deflection_m'] = -(P * L ** 3 / (3 * E * s['I']) + P * L / (s['kappa'] * G * s['A']))
        ref['tip_deflection_euler_bernoulli_m'] = -P * L ** 3 / (3 * E * s['I'])
        ref['midspan_bending_stress_pa'] = P * (L / 2) * s['c'] / s['I']
    if case['analysis'] == 'simply_supported_uniform':
        ref['midspan_deflection_m'] = -(5 * P * L ** 3 / (384 * E * s['I']) + P * L / (8 * s['kappa'] * G * s['A']))
        ref['midspan_deflection_euler_bernoulli_m'] = -5 * P * L ** 3 / (384 * E * s['I'])
        ref['midspan_bending_stress_pa'] = -P * L / 8 * s['c'] / s['I']
    if case['analysis'] == 'simply_supported_point_load':
        # load P (-y) spread over the internal cross-section at x = a; references at x_m = measure_x_m <= a,
        # where shear force and moment are those of the beam (P b / L, P b x / L) away from the load section
        a = case['load_x_m']; b = L - a; x = case['measure_x_m']
        eb = P * b * x * (L * L - b * b - x * x) / (6 * L * E * s['I'])
        ref['measure_deflection_m'] = -(eb + P * b * x / (L * s['kappa'] * G * s['A']))
        ref['measure_deflection_euler_bernoulli_m'] = -eb
        ref['measure_bending_stress_pa'] = -P * b * x / L * s['c'] / s['I']
        ref['load_point_deflection_m'] = -(P * a * a * b * b / (3 * E * s['I'] * L) + P * a * b / (L * s['kappa'] * G * s['A']))
        ref['load_point_deflection_euler_bernoulli_m'] = -P * a * a * b * b / (3 * E * s['I'] * L)
        ref['support_reaction_n'] = [P * b / L, P * a / L]
    if case['analysis'] in ('cantilever_torque', 'cantilever_force_and_torque'):
        ref['tip_twist_rad'] = T * L / (G * s['J'])
        ref['midspan_surface_shear_pa'] = T * s['c'] / s['J']
    if case['analysis'] == 'cantilever_force_and_torque':
        ref['midspan_top_von_mises_pa'] = math.hypot(ref['midspan_bending_stress_pa'], math.sqrt(3) * ref['midspan_surface_shear_pa'])
    return ref


def _fit(nodes, comp, point):
    X = np.array([[1., *n['x']] for n in nodes]); y = np.array([n['s'][comp] for n in nodes])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    return float(coef @ np.array([1., *point])), float(np.sqrt(np.mean((X @ coef - y) ** 2)))


def reduce(case, out):
    L = case['length_m']; c = case['height_m'] / 2 if case['section'] == 'rect' else case['diameter_m'] / 2
    q = {}
    reg = {r['id']: r['nodes'] for r in out['regions']}; band = {b['id']: b['nodes'] for b in out['bands']}
    if 'tip' in reg:
        # least-squares in-plane rigid motion of the loaded end face: uy = a - theta*z, uz = b + theta*y
        tip = reg['tip']; rows, rhs = [], []
        for n in tip:
            y, z = n['x'][1], n['x'][2]
            rows += [[1., 0., -z], [0., 1., y]]; rhs += [n['u'][1], n['u'][2]]
        (a, b, theta), *_ = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)
        q['tip_deflection_m'] = float(a); q['tip_twist_rad'] = float(theta)
    if case['analysis'] == 'simply_supported_point_load':
        xm = case['measure_x_m']; m = band['measure']
        X = np.array([[1., *n['x']] for n in m])
        coef, *_ = np.linalg.lstsq(X, np.array([n['u'][1] for n in m]), rcond=None)
        q['measure_deflection_m'] = float(coef @ np.array([1., xm, 0., 0.]))
        q['measure_bending_stress_pa'], q['bending_fit_rms_pa'] = _fit(m, 0, (xm, c, 0.))
        ld = band['load']
        q['load_point_deflection_m'] = sum(n['u'][1] for n in ld) / len(ld)
        return q
    mid = band['mid']
    if case['analysis'] == 'simply_supported_uniform':
        q['midspan_deflection_m'] = sum(n['u'][1] for n in mid) / len(mid)
        q['midspan_bending_stress_pa'], q['bending_fit_rms_pa'] = _fit(mid, 0, (L / 2, c, 0.))
    else:
        q['midspan_bending_stress_pa'], q['bending_fit_rms_pa'] = _fit(mid, 0, (L / 2, c, 0.))
        q['midspan_surface_shear_pa'], q['shear_fit_rms_pa'] = _fit(mid, 5, (L / 2, c, 0.))
        q['midspan_top_von_mises_pa'] = math.hypot(q['midspan_bending_stress_pa'], math.sqrt(3) * q['midspan_surface_shear_pa'])
    return q


def _worker_case(case, mat, h, step_file, work_dir):
    L = case['length_m']; P = case.get('force_n', 0.); T = case.get('torque_nm', 0.)
    half = (case['height_m'] if case['section'] == 'rect' else case['diameter_m']) / 2
    req = {'step_file': step_file, 'step_scale_to_m': 1e-3, 'mesh_size_m': h, 'work_dir': work_dir, 'material': mat,
           'bands': [{'id': 'mid', 'x_m': L / 2, 'half_width_m': 0.6 * h}], 'report_regions': [], 'tractions': []}
    if case['analysis'] == 'simply_supported_point_load':
        a = case['load_x_m']
        req['split_x_m'] = [a]
        req['bands'] = [{'id': 'measure', 'x_m': case['measure_x_m'], 'half_width_m': 0.6 * h},
                        {'id': 'load', 'x_m': a, 'half_width_m': 1e-9 + 1e-6 * L}]
        req['constraints'] = [{'region': {'plane': 'x', 'value_m': 0.}, 'dofs': [2, 3]},
                              {'region': {'plane': 'x', 'value_m': L}, 'dofs': [2, 3]},
                              {'region': {'point_m': [0., 0., 0.]}, 'dofs': [1]}]
        req['report_regions'] = [{'id': 'support_a', 'region': {'plane': 'x', 'value_m': 0.}}]
        req['tractions'].append({'region': {'plane': 'x', 'value_m': a}, 'kind': 'uniform_force', 'force_n': [0., -P, 0.]})
    elif case['analysis'] == 'simply_supported_uniform':
        req['constraints'] = [{'region': {'plane': 'x', 'value_m': 0.}, 'dofs': [2, 3]},
                              {'region': {'plane': 'x', 'value_m': L}, 'dofs': [2, 3]},
                              {'region': {'point_m': [0., 0., 0.]}, 'dofs': [1]}]
        req['tractions'].append({'region': {'plane': 'y', 'value_m': half}, 'kind': 'uniform_force', 'force_n': [0., -P, 0.]})
    else:
        req['constraints'] = [{'region': {'plane': 'x', 'value_m': 0.}, 'dofs': [1, 2, 3]}]
        req['report_regions'] = [{'id': 'tip', 'region': {'plane': 'x', 'value_m': L}}]
        if P:
            req['tractions'].append({'region': {'plane': 'x', 'value_m': L}, 'kind': 'uniform_force', 'force_n': [0., -P, 0.]})
        if T:
            req['tractions'].append({'region': {'plane': 'x', 'value_m': L}, 'kind': 'torque_x', 'torque_nm': T})
    return req


def search(spec, artifacts=None):
    if set(spec) != {'material', 'cases', 'mesh_divisions', 'tolerances', 'timeout_s'}:
        raise ValueError('fem_solid spec: material, cases, mesh_divisions, tolerances, timeout_s')
    divs = spec['mesh_divisions']
    if not (isinstance(divs, list) and 2 <= len(divs) <= 4 and all(type(d) is int and 2 <= d <= 10 for d in divs) and divs == sorted(set(divs))):
        raise ValueError('mesh_divisions: 2..4 increasing ints in 2..10 (elements across the section)')
    if artifacts is None:
        raise ValueError('fem_solid needs a run folder for its STEP, mesh and solver files')
    for case in spec['cases']:
        if case['analysis'] not in ANALYSES or case['section'] not in ('rect', 'circle'):
            raise ValueError('unsupported case')
        if case['analysis'] == 'simply_supported_point_load':
            L = case['length_m']; a = case.get('load_x_m'); x = case.get('measure_x_m')
            if not (isinstance(a, float) and isinstance(x, float) and 0 < x < a < L):
                raise ValueError('point load case: 0 < measure_x_m < load_x_m < length_m')
        if not set(case.get('report_only', [])) <= {'load_point_deflection_m'}:
            raise ValueError('report_only may only list load_point_deflection_m')
    mat = spec['material']; tol = spec['tolerances']
    limitations = ['Linear elastic, small strain, isotropic material with assumed constants; quadratic tetrahedra; '
                   'clamped faces restrain Poisson contraction, so the 3D clamp is slightly stiffer than the beam models.',
                   'Closed forms are Euler-Bernoulli/Timoshenko beam and Saint-Venant circular torsion; stresses are '
                   'compared at mid-span away from load and support regions only. No contact, fatigue, stress '
                   'concentration at real fillets or keyways, plasticity or buckling.']
    cad_dir = artifacts / 'cad'; cad_dir.mkdir(parents=True, exist_ok=True)
    parts = [{'id': c['id'], 'shape': 'box' if c['section'] == 'rect' else 'cylinder', 'length_mm': c['length_m'] * 1e3,
              **({'width_mm': c['width_m'] * 1e3, 'height_mm': c['height_m'] * 1e3} if c['section'] == 'rect'
                 else {'diameter_mm': c['diameter_m'] * 1e3})} for c in spec['cases']]
    cad = run_worker('cad', 'cad_prismatic.py', {'step_dir': str(cad_dir.resolve()), 'parts': parts}, 600)
    if cad['status'] != 'executed':
        return {'schema_version': 1, 'backend': {}, 'cad_run': cad, 'summary': {'status': 'backend_cad_' + cad['status'], 'failed_checks': []},
                'limitations': limitations}
    results, checks, backend = [], [], {'cad': cad['output']['backend']}
    def gate(name, value, limit, ok):
        checks.append({'check': name, 'value': value, 'limit': limit, 'passed': bool(ok)})
    for case in spec['cases']:
        ref = references(case, mat); size = case['height_m'] if case['section'] == 'rect' else case['diameter_m']
        levels = []
        for n in divs:
            h = size / n; wd = (artifacts / 'fem' / case['id'] / ('div%d' % n)).resolve()
            req = _worker_case(case, mat, h, str((cad_dir / (case['id'] + '.step')).resolve()), str(wd))
            run = run_worker('structural', 'fem_solid.py', req, spec['timeout_s'])
            if run['status'] != 'executed' or run['output'].get('status') != 'solved':
                levels.append({'divisions': n, 'status': run['status'] if run['status'] != 'executed' else run['output'].get('status'),
                               'worker_run': {k: v for k, v in run.items() if k != 'output'}})
                continue
            out = run.pop('output'); backend['structural'] = out['backend']
            q = reduce(case, out)
            applied = out['load_resultant_n']; reac = out['constraint_reaction_n']
            levels.append({'divisions': n, 'status': 'solved', 'mesh': out['mesh'], 'quantities': q,
                           'load_resultant_n': applied, 'constraint_reaction_n': reac,
                           'load_on_constrained_dofs_n': out['load_on_constrained_dofs_n'], 'load_moment_origin_nm': out['load_moment_origin_nm'],
                           'applied_loads': out['applied_loads'], 'files': ['fem/%s/div%d/%s' % (case['id'], n, f) for f in out['files']],
                           'ccx_wall_time_s': out['ccx_wall_time_s'], 'worker_run': run})
        solved = [l for l in levels if l['status'] == 'solved']
        entry = {'id': case['id'], 'case': case, 'reference': ref, 'levels': levels}
        if len(solved) != len(divs):
            gate(case['id'] + ':all_meshes_solved', len(solved), len(divs), False); results.append(entry); continue
        fine, prev = solved[-1], solved[-2]
        scale = max(abs(x) for x in fine['load_resultant_n']) or 1.
        # loads that fall on constrained degrees of freedom go straight to the support and are not in RF
        eq = max(abs(a - c + r) for a, c, r in zip(fine['load_resultant_n'], fine['load_on_constrained_dofs_n'], fine['constraint_reaction_n']))
        if case['analysis'] != 'cantilever_torque':
            gate(case['id'] + ':equilibrium_rel', eq / scale, tol['equilibrium_rel'], eq / scale <= tol['equilibrium_rel'])
        comparisons = {}
        for key, r in ref.items():
            if key not in fine['quantities'] or 'euler_bernoulli' in key:
                continue
            v = fine['quantities'][key]; rel = abs(v - r) / abs(r)
            conv = abs(v - prev['quantities'][key]) / abs(r)
            comparisons[key] = {'fem': v, 'reference': r, 'relative_error': rel, 'relative_change_last_refinement': conv}
            if key in case.get('report_only', []):
                comparisons[key]['gated'] = False
                continue
            kind = 'stress' if key.endswith('_pa') else 'displacement'
            gate(case['id'] + ':' + key + ':error_rel', rel, tol[kind + '_rel'], rel <= tol[kind + '_rel'])
            gate(case['id'] + ':' + key + ':convergence_rel', conv, tol['convergence_rel'], conv <= tol['convergence_rel'])
        entry['comparisons'] = comparisons
        if case['section'] == 'rect' and case['analysis'] != 'simply_supported_point_load':
            native = beam_solve({'length_m': case['length_m'], 'young_pa': mat['young_pa'], 'second_moment_m4': _section(case, mat['poisson'])['I'],
                                 'elements': 20, 'support': 'cantilever' if case['analysis'] == 'cantilever_tip_force' else 'simple',
                                 'point_loads': [{'x_m': case['length_m'], 'force_n': -case['force_n']}] if case['analysis'] == 'cantilever_tip_force' else [],
                                 'uniform_load_n_m': -case['force_n'] / case['length_m'] if case['analysis'] == 'simply_supported_uniform' else 0.})
            entry['native_beam_fem_max_deflection_m'] = native['max_nodal_deflection_m']
        results.append(entry)
    failed = [c['check'] for c in checks if not c['passed']]
    return {'schema_version': 1, 'backend': backend, 'material': mat, 'cases': results, 'checks': checks,
            'summary': {'status': 'checks_passed' if not failed else 'checks_failed', 'failed_checks': failed},
            'limitations': limitations}
