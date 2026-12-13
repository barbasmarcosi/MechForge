"""E022: clearance of rotating parts with python-fcl, with a certified sweep instead of sampling.

Sampling poses (as E018 does with OpenCASCADE) says nothing about the motion between samples. This
task tessellates STEP solids, uses FCL distance queries, and advances the motion by steps no larger
than the current clearance divided by a bound on how fast any surface point can move, so the true
clearance stays positive over the whole interval (workers/fcl_sweep.py gives the bound). It is a
certificate for the tessellated geometry plus the tessellation deflection reported by OpenCASCADE,
not for the exact B-rep, and only for the rigid kinematics given (fixed axes, exact ratio).

Checks, all against references computed outside FCL:
- orbit validation: a sphere on a 5 mm orbit passes a fixed sphere. Both end poses are clear, so
  end-pose sampling misses the contact; the closed-form contact angle is 2*asin(0.2) before 60 deg.
  The sweep must stop before that angle with exact distance at most floor + 2*deflection, and FCL's
  own continuous collision (screw motion, conservative advancement) must land within 2*deflection.
- gear pairs from E018 runs (their STEP files are copied into this run): FCL mesh distance at each
  E018 pose against the OpenCASCADE B-rep distance (within the sum of deflections), collision
  where OpenCASCADE found common volume; the sweep result against the E018 flank-gap formula
  g = jt*cos(alpha)/2 + delta_a*sin(alpha): clear with a positive certified bound when g exceeds the
  geometry tolerance, contact when g is below minus that tolerance; the sweep's minimum mesh
  distance within the E018 geometry tolerance of g.
- FCL continuous collision on each gear pair, compared with the sweep (reported as an evaluation
  of FCL's CCD, gated like every other check).
"""
import json
import math
import shutil
from pathlib import Path

from .backends import run_worker

ROOT = Path(__file__).resolve().parents[1]
KEYS = {'tessellation', 'floor_m', 'ccd_steps', 'gear_runs', 'extra_cases', 'timeout_s'}


def _check(spec):
    if set(spec) != KEYS:
        raise ValueError('collision_sweep spec requires ' + ', '.join(sorted(KEYS)))
    t = spec['tessellation']
    if set(t) != {'linear_m', 'angular_rad'} or not (0 < t['linear_m'] <= 1e-4 and 0 < t['angular_rad'] <= 0.5):
        raise ValueError('tessellation: linear_m in (0, 1e-4], angular_rad in (0, 0.5]')
    if not 0 < spec['floor_m'] <= 1e-4 or type(spec['ccd_steps']) is not int or not 0 <= spec['ccd_steps'] <= 100:
        raise ValueError('floor_m in (0, 1e-4], ccd_steps int in 0..100')
    for r in spec['gear_runs']:
        p = (ROOT / r).resolve()
        if ROOT not in p.parents or not (p / 'result.json').is_file():
            raise ValueError('gear run must be a folder inside the repository holding result.json: ' + r)


def search(spec, artifacts=None):
    _check(spec)
    if artifacts is None:
        raise ValueError('collision_sweep needs a run folder for its inputs and STEP files')
    limitations = ['Rigid bodies on fixed parallel axes with an exact angle ratio; no shaft deflection, bearing play, '
                   'tooth deflection or manufacturing error.',
                   'Certified for the tessellated solids plus the deflection OpenCASCADE reports for its own '
                   'triangulation; that deflection is an estimate from the mesher, not a proven bound.',
                   'Gear solids are the E018 CQ Gears STEP files; the gap formula is the E018 one.']
    inp = artifacts / 'inputs'; inp.mkdir(parents=True, exist_ok=True)
    cad = artifacts / 'cad'; cad.mkdir(parents=True, exist_ok=True)
    R, MM = 5e-3, 1e-3
    bodies = [{'id': 'orbit', 'sphere': {'radius_m': 1e-3, 'center_m': [R, 0., 0.]}, 'step_dir': str(cad.resolve())},
              {'id': 'fixed60', 'sphere': {'radius_m': 1e-3, 'center_m': [R * math.cos(math.pi / 3), R * math.sin(math.pi / 3), 0.]},
               'step_dir': str(cad.resolve())}]
    pairs = [{'id': 'orbit_validation', 'a': 'orbit', 'b': 'fixed60', 'center_distance_m': 0., 'ratio': 0.,
              'theta_a0_rad': 0., 'theta_b0_rad': 0., 'theta_a1_rad': math.pi / 2, 'poses': [[0., 0.], [math.pi / 2, 0.]],
              'floor_m': spec['floor_m'], 'ccd_steps': 1}]
    meta = {}
    for rel in spec['gear_runs']:
        src = (ROOT / rel).resolve(); name = src.name; dst = inp / name; dst.mkdir()
        for f in ('request.json', 'result.json'):
            shutil.copy(src / f, dst / f)
        greq = json.loads((src / 'request.json').read_text())['spec']; gres = json.loads((src / 'result.json').read_text())
        ids = []
        for g in gres['gears']:
            shutil.copy(src / g['step']['path'], dst / g['step']['file'])
            bid = name + ':' + g['name']; ids.append(bid)
            bodies.append({'id': bid, 'step_file': str((dst / g['step']['file']).resolve())})
        z1, z2 = greq['teeth']; jt = gres['derived']['measured_circumferential_backlash_mm'] * MM
        alpha = math.radians(greq['pressure_angle_deg']); a_nom = gres['mesh']['nominal_center_distance_m']
        cases = [(s['case'], s['center_distance_m'], s['rows']) for s in gres['mesh']['sweeps']]
        cases += [(c['label'], a_nom + c['center_delta_m'], []) for c in spec['extra_cases'] if c['run'] == rel]
        for label, a, rows in cases:
            pid = name + ':' + label
            pairs.append({'id': pid, 'a': ids[0], 'b': ids[1], 'center_distance_m': a, 'ratio': -z1 / z2,
                          'theta_a0_rad': 0., 'theta_b0_rad': gres['mesh']['driven_phase_rad'], 'theta_a1_rad': 2 * math.pi / z1,
                          'poses': [[r['theta1_rad'], r['theta2_rad']] for r in rows], 'floor_m': spec['floor_m'],
                          'ccd_steps': spec['ccd_steps']})
            meta[pid] = {'gap_m': jt * math.cos(alpha) / 2 + (a - a_nom) * math.sin(alpha), 'tol_m': greq['geometry_tolerance_m'],
                         'occ_rows': rows, 'run': rel, 'center_distance_m': a}
    run = run_worker('cad', 'fcl_sweep.py', {'bodies': bodies, 'tessellation': spec['tessellation'], 'pairs': pairs}, spec['timeout_s'])
    base = {'schema_version': 1, 'worker_run': {k: v for k, v in run.items() if k != 'output'}, 'limitations': limitations}
    if run['status'] != 'executed':
        return {**base, 'backend': {}, 'summary': {'status': 'backend_' + run['status'], 'failed_checks': []}}
    out = run['output']; info = out['bodies']; checks = []

    def gate(name, value, limit, ok, kind='method'):
        checks.append({'check': name, 'kind': kind, 'value': value, 'limit': limit, 'passed': bool(ok)})

    reports = []
    for p in out['pairs']:
        sw = p['sweep']; pid = p['id']; src = next(q for q in pairs if q['id'] == pid)
        dsum = info[src['a']]['deflection_m'] + info[src['b']]['deflection_m']
        rep = {'id': pid, 'sweep': {k: v for k, v in sw.items() if k != 'samples'}, 'fcl_ccd': p['fcl_ccd'], 'poses': p['poses']}
        ccd_hit = [c for c in p['fcl_ccd'] if c['collide']]
        if pid == 'orbit_validation':
            exact = math.pi / 3 - 2 * math.asin(0.2)
            dex = lambda th: 2 * R * math.sin((math.pi / 3 - th) / 2) - 2e-3  # noqa: E731 - exact sphere distance, m
            rep['reference'] = {'contact_theta_rad': exact}
            gate(pid + ':end_poses_clear', [q['mesh_distance_m'] for q in p['poses']], 0., all(q['mesh_distance_m'] > 0 for q in p['poses']))
            gate(pid + ':sweep_stops', sw['status'], 'contact|below_floor', sw['status'] in ('contact', 'below_floor'))
            th = sw['stopped_at_theta_a_rad']; d_at = dex(th)
            gate(pid + ':exact_distance_at_stop_m', d_at, [0., spec['floor_m'] + 2 * dsum], 0. <= d_at <= spec['floor_m'] + 2 * dsum)
            if ccd_hit:
                dc = dex(ccd_hit[0]['theta_a_contact_rad'])
                gate(pid + ':fcl_ccd_exact_distance_at_contact_m', dc, 2 * dsum, abs(dc) <= 2 * dsum, 'fcl_ccd')
            else:
                gate(pid + ':fcl_ccd_detects_contact', False, True, False, 'fcl_ccd')
        else:
            m = meta[pid]; g = m['gap_m']; tol = m['tol_m']; rep['reference'] = {'flank_gap_formula_m': g, 'geometry_tolerance_m': tol}
            for row, q in zip(m['occ_rows'], p['poses']):
                tag = '%s:pose_theta1_%.4f:' % (pid, row['theta1_rad'])
                if row['common_volume_mm3'] > 0:
                    gate(tag + 'fcl_collides_where_occ_overlaps', q['mesh_collide'], True, q['mesh_collide'])
                else:
                    err = abs(q['mesh_distance_m'] - row['min_distance_mm'] * 1e-3)
                    gate(tag + 'fcl_vs_occ_distance_m', err, dsum + 1e-10, err <= dsum + 1e-10)
            if g > tol:
                gate(pid + ':sweep_certifies_clear', sw['status'], 'clear', sw['status'] == 'clear')
                lb = sw['certified_lower_bound_m']
                gate(pid + ':certified_lower_bound_positive_m', lb, 0., lb is not None and lb > 0)
                err = abs(sw['min_mesh_distance_m'] - g)
                gate(pid + ':min_distance_vs_gap_formula_m', err, tol, err <= tol)
                if spec['ccd_steps'] > 0:  # with CCD off there is no CCD answer to gate (E044)
                    gate(pid + ':fcl_ccd_agrees_clear', len(ccd_hit), 0, not ccd_hit, 'fcl_ccd')
            elif g < -tol:
                gate(pid + ':sweep_finds_contact', sw['status'], 'contact|below_floor', sw['status'] in ('contact', 'below_floor'))
                if spec['ccd_steps'] > 0:
                    gate(pid + ':fcl_ccd_agrees_contact', len(ccd_hit), '>0', bool(ccd_hit), 'fcl_ccd')
            else:
                rep['note'] = 'gap within the geometry tolerance of zero; recorded, not gated'
            if spec['ccd_steps'] == 0:
                rep['fcl_ccd_status'] = 'not_run (ccd_steps 0)'
        reports.append(rep)
    failed = [c['check'] for c in checks if not c['passed']]
    method_failed = [c['check'] for c in checks if not c['passed'] and c['kind'] == 'method']
    return {**base, 'backend': out['backend'], 'bodies': info, 'pairs': reports, 'checks': checks,
            'raw_samples': {p['id']: p['sweep']['samples'] for p in out['pairs']},
            'summary': {'status': 'checks_passed' if not failed else 'checks_failed', 'failed_checks': failed,
                        'method_failed_checks': method_failed,
                        'fcl_ccd_failed_checks': [c for c in failed if c not in method_failed]}}
