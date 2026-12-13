"""E018: involute spur gear solids from CQ Gears (cad profile), independently measured.

The generator (cq_gears) produces the solids; acceptance is decided here from OpenCASCADE
measurements of those solids against textbook spur-gear geometry (ISO 21771 / standard
involute relations), never from the generator's own attributes:
- tooth thickness on the pitch circle s = m*(pi/2 - b*tan(alpha)), b = cq_gears backlash input;
- involute thickness s(r) = 2r*(s/d + inv(alpha) - inv(alpha_r)) at radii between root and tip;
- no material outside the tip radius m*(z/2 + 1);
- tooth count on the pitch circle equals z;
- STEP export re-imported with the same volume;
- meshing: no common volume and positive minimum distance at every sampled phase when backlash
  is designed in; per-flank normal gap compared with
  g = (pi*m - s1_meas - s2_meas)*cos(alpha)/2 + delta_a*sin(alpha).
The geometric tolerance (5 micrometres, i.e. 1 % of a 0.5 mm module) is a modelling tolerance for
spline-approximated CAD, chosen after the first measurement of the generated solids; it is not a
manufacturing tolerance. Sampling a meshing cycle is not a proof of non-interference between samples.
"""
import math

from .backends import run_worker

KEYS = {'module_m', 'teeth', 'width_m', 'bore_m', 'density_kg_m3', 'pressure_angle_deg', 'cq_gears_backlash',
        'mesh_samples', 'center_delta_m', 'geometry_tolerance_m', 'timeout_s'}


def _check(spec):
    if set(spec) != KEYS:
        raise ValueError('gear_cad spec requires ' + ', '.join(sorted(KEYS)))
    z = spec['teeth']
    if not (isinstance(z, list) and len(z) == 2 and all(type(t) is int and 8 <= t <= 200 for t in z)):
        raise ValueError('teeth must be two ints in 8..200')
    for k in ('module_m', 'width_m', 'bore_m', 'density_kg_m3', 'geometry_tolerance_m', 'center_delta_m'):
        if type(spec[k]) not in (int, float) or not math.isfinite(spec[k]) or spec[k] <= 0:
            raise ValueError(k + ' must be positive')
    if not 0 <= spec['cq_gears_backlash'] < 1:
        raise ValueError('cq_gears_backlash out of range')
    if type(spec['mesh_samples']) is not int or not 2 <= spec['mesh_samples'] <= 48:
        raise ValueError('mesh_samples must be an int in 2..48')
    m, bore = spec['module_m'], spec['bore_m']
    if bore / 2 >= m * (min(z) / 2 - 1.25):
        raise ValueError('bore reaches the dedendum circle')


def _inv(a):
    return math.tan(a) - a


def search(spec, artifacts=None):
    _check(spec)
    m = spec['module_m']; z1, z2 = spec['teeth']; alpha = math.radians(spec['pressure_angle_deg'])
    tol_mm = spec['geometry_tolerance_m'] * 1e3
    payload = {k: spec[k] for k in ('module_m', 'teeth', 'width_m', 'bore_m', 'density_kg_m3', 'mesh_samples',
                                     'center_delta_m', 'cq_gears_backlash')}
    payload['pressure_angle_deg'] = spec['pressure_angle_deg']
    if artifacts is not None:
        (artifacts / 'cad').mkdir(parents=True, exist_ok=True)
        payload['step_dir'] = str((artifacts / 'cad').resolve())
    run = run_worker('cad', 'cq_gear_pair.py', payload, spec['timeout_s'])
    limitations = [
        'cq_gears 0.62 spur geometry: root fillet is a circular arc; flanks start at max(base, dedendum) circle; '
        'no undercut model; profile is a spline fit of sampled involute points.',
        'Geometry checks are planar sections at mid-width plus volume and distance queries; sampling of the '
        'meshing cycle is not a proof of non-interference between samples.',
        'Mass properties use a uniform assumed density; no material, strength, wear, accuracy grade or '
        'manufacturing validation. Not suitable for fabrication without independent review.']
    if run['status'] != 'executed':
        return {'schema_version': 1, 'backend': {}, 'worker_run': {k: v for k, v in run.items() if k != 'output'},
                'summary': {'status': 'backend_' + run['status'], 'failed_checks': []}, 'limitations': limitations}
    out = run.pop('output')
    checks = []
    def gate(name, value, limit, ok):
        checks.append({'check': name, 'value': value, 'limit': limit, 'passed': bool(ok)})
    measured_s = []
    for g in out['gears']:
        G = g['geometry']; z = g['teeth']; r0 = m * z / 2 * 1e3
        s_exp = m * 1e3 * (math.pi / 2 - spec['cq_gears_backlash'] * math.tan(alpha))
        gate(g['name'] + ':valid_solid', g['valid_solid'], True, g['valid_solid'])
        gate(g['name'] + ':teeth_on_pitch_circle', G['teeth_counted_at_pitch_circle'], z,
             G['teeth_counted_at_pitch_circle'] == z)
        p = G['pitch_tooth_thickness_mm']
        err = max(abs(p['min'] - s_exp), abs(p['max'] - s_exp))
        gate(g['name'] + ':pitch_thickness_error_mm', err, tol_mm, err <= tol_mm)
        measured_s.append(.5 * (p['min'] + p['max']))
        inv_err = 0.
        for f in G['involute_thickness']:
            ar = math.acos(r0 * math.cos(alpha) / f['radius_mm'])
            ref = 2 * f['radius_mm'] * (s_exp / (2 * r0) + _inv(alpha) - _inv(ar))
            inv_err = max(inv_err, abs(f['thickness_mm_max'] - ref), abs(f['thickness_mm_min'] - ref))
            if f['arcs'] != z:
                inv_err = math.inf
        gate(g['name'] + ':involute_thickness_error_mm', inv_err, tol_mm, inv_err <= tol_mm)
        ra = m * (z / 2 + 1) * 1e3
        gate(g['name'] + ':material_outside_tip_rad', G['material_outside_tip_rad'], 0., G['material_outside_tip_rad'] == 0)
        gate(g['name'] + ':tip_radius_mm', G['bbox_xy_halfwidth_mm'], ra, abs(G['bbox_xy_halfwidth_mm'] - ra) <= tol_mm)
        if 'step' in g:
            rel = abs(g['step']['reimported_volume_m3'] - g['mass']['volume_m3']) / g['mass']['volume_m3']
            gate(g['name'] + ':step_reimport_volume_rel', rel, 1e-9, rel <= 1e-9)
            g['step']['path'] = 'cad/' + g['step']['file']
        pr = g['pitch_annulus_proxy']
        g['proxy_comparison'] = {'mass_ratio': g['mass']['mass_kg'] / pr['mass_kg'],
                                 'inertia_ratio': g['mass']['polar_inertia_kg_m2'] / pr['polar_inertia_kg_m2']}
    jt = math.pi * m * 1e3 - sum(measured_s)
    sweeps = out['mesh']['sweeps']
    for s in sweeps:
        da_mm = (s['center_distance_m'] - out['mesh']['nominal_center_distance_m']) * 1e3
        expected_gap = jt * math.cos(alpha) / 2 + da_mm * math.sin(alpha)
        vol = max(r['common_volume_mm3'] for r in s['rows'])
        dmin = min(r['min_distance_mm'] for r in s['rows']); dmax = max(r['min_distance_mm'] for r in s['rows'])
        s['expected_flank_gap_mm'] = expected_gap
        s['common_volume_max_mm3'] = vol; s['min_distance_range_mm'] = [dmin, dmax]
        if expected_gap > tol_mm:
            gate('mesh:' + s['case'] + ':common_volume_mm3', vol, 0., vol == 0)
            err = max(abs(dmin - expected_gap), abs(dmax - expected_gap))
            gate('mesh:' + s['case'] + ':flank_gap_error_mm', err, tol_mm, err <= tol_mm)
        elif expected_gap < -tol_mm:
            gate('mesh:' + s['case'] + ':interference_detected', vol, '>0', vol > 0)
        else:
            s['note'] = 'expected gap within the geometric tolerance of zero; reported, not gated'
    failed = [c['check'] for c in checks if not c['passed']]
    contact_ratio = None
    ra1, ra2 = m * (z1 / 2 + 1), m * (z2 / 2 + 1); rb1, rb2 = m * z1 / 2 * math.cos(alpha), m * z2 / 2 * math.cos(alpha)
    a = m * (z1 + z2) / 2
    contact_ratio = (math.sqrt(ra1 ** 2 - rb1 ** 2) + math.sqrt(ra2 ** 2 - rb2 ** 2) - a * math.sin(alpha)) / (math.pi * m * math.cos(alpha))
    return {'schema_version': 1, 'backend': out['backend'], 'units': out['units'],
            'worker_run': run, 'gears': out['gears'], 'mesh': out['mesh'],
            'derived': {'measured_circumferential_backlash_mm': jt, 'nominal_contact_ratio': contact_ratio,
                        'ratio': -z2 / z1},
            'checks': checks,
            'summary': {'status': 'checks_passed' if not failed else 'checks_failed', 'failed_checks': failed},
            'limitations': limitations}
