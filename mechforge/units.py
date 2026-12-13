"""E021: Pint unit checks at MechForge's system boundaries.

MechForge keeps SI internally and writes CAD (STEP) in millimetres. Every number in a request or
result carries its unit in the key suffix (``length_m``, ``tip_radius_mm``, ``torque_nm``,
``omega_rad_s``). This module checks that convention with Pint, independently of the code that did
the conversions:

1. ``audit_keys``: every numeric key whose suffix names a unit is parsed with Pint, and keys whose
   name states a physical quantity (torque, stress, mass, energy, ...) must carry a unit of that
   dimension. Keys without a unit suffix are counted, not failed.
2. Boundary checks per task (``check_run``): values that crossed a boundary are recomputed with
   Pint quantities from the request and compared with what came back, so a mm/m slip shows up
   as a factor of 1000:
   - fem_solid: CAD STEP (mm) -> Gmsh mesh (m) extents against the case dimensions; closed-form
     references recomputed with units; applied load resultant and moment against the request.
   - gear_cad: measured tip radius and centre distance (mm, from the STEP solid) against the
     module (m); mass = density x volume.
   - components: table dimensions (mm) against the recorded SI dimensions and the solid's extents.
   - rotor_modal: disk and rotor masses recomputed from the request geometry and density.
Suffix ``nm`` means newton metre (torque), never nanometre.

Pint is a dependency of the ``core`` profile only; without it every check reports
``status: unavailable`` and nothing is claimed.
"""
import argparse
import json
import math
import re
from pathlib import Path

try:
    import pint
    UREG = pint.UnitRegistry()
    Q_ = UREG.Quantity
except ImportError:  # pragma: no cover - exercised by test_units when Pint is absent
    pint = UREG = Q_ = None

# Longest suffix first. Qualifiers such as _max/_min/_range after the unit are stripped first.
SUFFIX_UNITS = [
    ('_kg_m2', 'kg*m**2'), ('_kg_m3', 'kg/m**3'), ('_n_s_m', 'N*s/m'), ('_n_m', 'N/m'),
    ('_rad_s2', 'rad/s**2'), ('_m_s2', 'm/s**2'), ('_rad_s', 'rad/s'), ('_m_s', 'm/s'),
    ('_per_s2', '1/s**2'), ('_per_s', '1/s'),
    ('_mm3', 'mm**3'), ('_mm', 'mm'), ('_m4', 'm**4'), ('_m3', 'm**3'), ('_m2', 'm**2'), ('_m', 'm'),
    ('_kg', 'kg'), ('_nm', 'N*m'), ('_n', 'N'), ('_pa', 'Pa'), ('_j', 'J'), ('_w', 'W'),
    ('_rad', 'rad'), ('_deg', 'deg'), ('_hz', 'Hz'), ('_s', 's'),
]
QUALIFIERS = ('_max', '_min', '_range')
# Name words that fix the physical quantity; checked in order, first match wins.
SEMANTIC = [
    ('polar_moment', '[length]**4'), ('inertia', '[mass]*[length]**2'), ('density', '[mass]/[length]**3'),
    ('stiffness', '[mass]/[time]**2'), ('damping', '[mass]/[time]'),
    ('torque', '[mass]*[length]**2/[time]**2'), ('stress', '[mass]/[length]/[time]**2'),
    ('shear', '[mass]/[length]/[time]**2'), ('von_mises', '[mass]/[length]/[time]**2'),
    ('young', '[mass]/[length]/[time]**2'), ('energy', '[mass]*[length]**2/[time]**2'),
    ('work', '[mass]*[length]**2/[time]**2'), ('kinetic', '[mass]*[length]**2/[time]**2'),
    ('potential', '[mass]*[length]**2/[time]**2'), ('power', '[mass]*[length]**2/[time]**3'),
    ('force', '[mass]*[length]/[time]**2'), ('reaction', '[mass]*[length]/[time]**2'),
    ('mass', '[mass]'), ('volume', '[length]**3'), ('area', '[length]**2'),
    ('omega', '1/[time]'), ('velocity', '[length]/[time]'), ('acceleration', '[length]/[time]**2'),
    ('deflection', '[length]'), ('diameter', '[length]'), ('radius', '[length]'), ('length', '[length]'),
    ('width', '[length]'), ('height', '[length]'), ('distance', '[length]'), ('thickness', '[length]'),
    ('position', '[length]'), ('time', '[time]'), ('duration', '[time]'), ('timeout', '[time]'),
    ('twist', ''), ('angle', ''), ('theta', ''), ('phase', ''),
]
NORMALISED = ('scaled', 'rel', 'ratio', 'fraction', 'condition', 'index', 'error_per')


def available():
    return UREG is not None


def key_unit(key):
    """Unit string encoded in a key's suffix, or None."""
    k = key.lower()
    for q in QUALIFIERS:
        if k.endswith(q):
            k = k[:-len(q)]
    for suf, unit in SUFFIX_UNITS:
        if k.endswith(suf) and len(k) > len(suf):
            return unit
    return None


def _numeric(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return True
    return isinstance(v, list) and len(v) > 0 and all(_numeric(x) or x is None for x in v) and any(_numeric(x) for x in v)


def _expected(key):
    k = key.lower()
    if any(w in k for w in NORMALISED):
        return None
    for word, dim in SEMANTIC:
        if word in k:
            return dim
    return None


def audit_keys(obj, path=''):
    """Parse every unit suffix with Pint and check it against the quantity the name states."""
    out = {'unit_keys': 0, 'unitless_numeric_keys': 0, 'mismatches': [], 'unparsed': []}
    seen_unitless = set()

    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                if _numeric(v) or v is None:
                    u = key_unit(k)
                    if u is None:
                        if _numeric(v) and k not in seen_unitless:
                            seen_unitless.add(k); out['unitless_numeric_keys'] += 1
                    else:
                        out['unit_keys'] += 1
                        try:
                            dim = UREG.parse_units(u).dimensionality
                        except Exception as e:  # noqa: BLE001
                            out['unparsed'].append({'key': p + k, 'unit': u, 'error': str(e)}); continue
                        exp = _expected(k)
                        if exp is not None:
                            want = UREG.parse_units('dimensionless').dimensionality if exp == '' else UREG.get_dimensionality(exp)
                            if dim != want:
                                out['mismatches'].append({'key': p + k, 'unit': u, 'unit_dimension': str(dim), 'name_implies': exp or 'angle'})
                walk(v, p + k + '.')
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, p + '[%d].' % i)
    walk(obj, path)
    # keep the report readable: one entry per distinct key pattern
    uniq = {}
    for m in out['mismatches']:
        uniq.setdefault(re.sub(r'\[\d+\]', '[]', m['key']), m)
    out['mismatches'] = list(uniq.values())
    return out


# Largest relative shortfall accepted for a mesh's node extent across a circular section. A mm/m
# slip is a factor of 1000, so this only has to separate "about d" from "wrong scale".
CIRCLE_SHORTFALL = 1e-2


class _Gate:
    def __init__(self):
        self.checks = []

    def within(self, name, got, lo, hi):
        try:
            g = got.to(lo.units).magnitude
        except Exception as e:  # noqa: BLE001
            self.checks.append({'check': name, 'passed': False, 'error': 'incompatible units: %s' % e}); return
        h = hi.to(lo.units).magnitude
        self.checks.append({'check': name, 'value': g, 'range': [lo.magnitude, h], 'unit': str(lo.units),
                            'passed': bool(lo.magnitude <= g <= h)})

    def close(self, name, got, ref, rel=1e-9, abs_=None):
        """got and ref are Pint quantities; compared in SI after conversion to ref's units."""
        try:
            g = got.to(ref.units).magnitude
        except Exception as e:  # noqa: BLE001 - incompatible dimensions is a failed check, not a crash
            self.checks.append({'check': name, 'passed': False, 'error': 'incompatible units: %s' % e}); return
        r = ref.magnitude; tol = abs_ if abs_ is not None else rel * max(abs(r), 1e-300)
        err = abs(g - r)
        self.checks.append({'check': name, 'value': g, 'reference': r, 'unit': str(ref.units),
                            'abs_error': err, 'limit': tol, 'passed': bool(err <= tol)})


def _fem(req, res, gate):
    mat = req['spec']['material']; E = Q_(mat['young_pa'], 'Pa'); nu = mat['poisson']; G = E / (2 * (1 + nu))
    for case in res['cases']:
        c = case['case']; cid = c['id']; L = Q_(c['length_m'], 'm')
        if c['section'] == 'rect':
            b, h = Q_(c['width_m'], 'm'), Q_(c['height_m'], 'm')
            A, I, cc, J, kap = b * h, b * h ** 3 / 12, h / 2, None, 10 * (1 + nu) / (12 + 11 * nu)
            span = [L, b, h]
        else:
            d = Q_(c['diameter_m'], 'm')
            A, I, cc, J, kap = math.pi * d ** 2 / 4, math.pi * d ** 4 / 64, d / 2, math.pi * d ** 4 / 32, 6 * (1 + nu) / (7 + 6 * nu)
            span = [L, d, d]
        P = Q_(c.get('force_n', 0.), 'N'); T = Q_(c.get('torque_nm', 0.), 'N*m'); ref = case['reference']
        a = c['analysis']
        if a in ('cantilever_tip_force', 'cantilever_force_and_torque'):
            gate.close(cid + ':ref_tip_deflection', Q_(ref['tip_deflection_m'], 'm'), -(P * L ** 3 / (3 * E * I) + P * L / (kap * G * A)))
            gate.close(cid + ':ref_bending_stress', Q_(ref['midspan_bending_stress_pa'], 'Pa'), P * (L / 2) * cc / I)
        if a == 'simply_supported_uniform':
            gate.close(cid + ':ref_midspan_deflection', Q_(ref['midspan_deflection_m'], 'm'),
                       -(5 * P * L ** 3 / (384 * E * I) + P * L / (8 * kap * G * A)))
            gate.close(cid + ':ref_bending_stress', Q_(ref['midspan_bending_stress_pa'], 'Pa'), -P * L / 8 * cc / I)
        if a in ('cantilever_torque', 'cantilever_force_and_torque'):
            gate.close(cid + ':ref_tip_twist', Q_(ref['tip_twist_rad'], 'rad'), (T * L / (G * J)).to('rad'))
            gate.close(cid + ':ref_surface_shear', Q_(ref['midspan_surface_shear_pa'], 'Pa'), T * cc / J)
        for lv in case['levels']:
            if lv.get('status') != 'solved':
                continue
            tag = '%s:div%d:' % (cid, lv['divisions']); bb = lv['mesh']['bbox_m']
            # extents along X, and across a rectangle, are exact; across a circle the nodes lie on the
            # circle but need not hit its extreme points, so the extent may fall short of d, never exceed it
            gate.close(tag + 'mesh_length_vs_case', Q_(bb[1][0] - bb[0][0], 'm'), L, rel=1e-9)
            for ax, name in ((1, 'y'), (2, 'z')):
                ext = Q_(bb[1][ax] - bb[0][ax], 'm')
                if c['section'] == 'rect':
                    gate.close(tag + 'mesh_extent_%s_vs_case' % name, ext, span[ax], rel=1e-9)
                else:
                    gate.within(tag + 'mesh_extent_%s_vs_case' % name, ext, span[ax] * (1 - CIRCLE_SHORTFALL), span[ax] * (1 + 1e-9))
            Fy = Q_(lv['load_resultant_n'][1], 'N')
            gate.close(tag + 'load_resultant_y', Fy, -P, abs_=1e-9 * max(P.magnitude, 1.))
            Mo = lv['load_moment_origin_nm']
            if T.magnitude:
                gate.close(tag + 'load_moment_x', Q_(Mo[0], 'N*m'), T, rel=1e-9)
            if a in ('cantilever_tip_force', 'cantilever_force_and_torque'):
                gate.close(tag + 'load_moment_z', Q_(Mo[2], 'N*m'), (-P * L).to('N*m'), rel=1e-9)


def _gear(req, res, gate):
    s = req['spec']; m = Q_(s['module_m'], 'm'); rho = Q_(s['density_kg_m3'], 'kg/m**3')
    z = s['teeth']; tol = Q_(s['geometry_tolerance_m'], 'm')
    for g in res['gears']:
        n = g['name']; geo = g['geometry']
        gate.close(n + ':tip_radius_step_mm_vs_module', Q_(geo['bbox_xy_halfwidth_mm'], 'mm'), m * (g['teeth'] / 2 + 1),
                   abs_=tol.to('m').magnitude)
        gate.close(n + ':mass_eq_density_x_volume', Q_(g['mass']['mass_kg'], 'kg'), (rho * Q_(g['mass']['volume_m3'], 'm**3')).to('kg'))
        gate.close(n + ':step_reimport_volume', Q_(g['step']['reimported_volume_m3'], 'm**3'), Q_(g['mass']['volume_m3'], 'm**3'), rel=1e-6)
    gate.close('mesh:nominal_center_distance', Q_(res['mesh']['nominal_center_distance_m'], 'm'), m * (z[0] + z[1]) / 2)


TABLE_MAP = {'bearing': [('bore_d_m', 'd'), ('outer_D_m', 'D'), ('width_B_m', 'B')],
             'screw': [('head_diameter_dk_m', 'dk'), ('head_height_k_m', 'k'), ('socket_s_m', 's')],
             'nut': [('across_flats_s_m', 's'), ('height_m_m', 'm')]}


def _components(req, res, gate):
    raw = {r['id']: r for r in res.get('raw_items', [])}
    for c in res['components']:
        r = raw.get(c['id'], {}); row = r.get('table_row', {}); dims = c['dimensions']
        for key, col in TABLE_MAP.get(c['kind'], []):
            if key in dims and col in row:
                gate.close(c['id'] + ':' + key + '_vs_table_mm', Q_(dims[key], 'm'), Q_(row[col], 'mm'), rel=1e-9)
        bb = r.get('measured', {}).get('bbox_mm')
        if c['kind'] == 'bearing' and bb:
            gate.close(c['id'] + ':step_outer_D_vs_record', Q_(bb['x'][1] - bb['x'][0], 'mm'), Q_(dims['outer_D_m'], 'm'), abs_=1e-6)
            gate.close(c['id'] + ':step_width_B_vs_record', Q_(bb['z'][1] - bb['z'][0], 'mm'), Q_(dims['width_B_m'], 'm'), abs_=1e-6)
        if c['kind'] == 'screw' and bb:
            gate.close(c['id'] + ':step_length_vs_record', Q_(-bb['z'][0], 'mm'), Q_(dims['length_m'], 'm'), abs_=1e-6)


def _rotor(req, res, gate):
    s = req['spec']; sh = s['shaft']; rho = Q_(sh['density_kg_m3'], 'kg/m**3')
    m_shaft = rho * math.pi / 4 * Q_(sh['diameter_m'], 'm') ** 2 * Q_(sh['length_m'], 'm')
    m_disks = Q_(0., 'kg')
    ross = res.get('ross') or {}
    for i, d in enumerate(s.get('disks', [])):
        if 'mass_kg' in d:  # lumped disk: ROSS must carry the requested mass and inertias unchanged
            md = Q_(d['mass_kg'], 'kg')
            if ross.get('disk_mass_kg'):
                gate.close('disk%d:mass_vs_request' % i, Q_(ross['disk_mass_kg'][i], 'kg'), md, rel=1e-9)
                gate.close('disk%d:Id_vs_request' % i, Q_(ross['disk_Id_kg_m2'][i], 'kg*m**2'), Q_(d['Id_kg_m2'], 'kg*m**2'), rel=1e-9)
                gate.close('disk%d:Ip_vs_request' % i, Q_(ross['disk_Ip_kg_m2'][i], 'kg*m**2'), Q_(d['Ip_kg_m2'], 'kg*m**2'), rel=1e-9)
        else:
            md = (rho * math.pi / 4 * (Q_(d['outer_diameter_m'], 'm') ** 2 - Q_(d['inner_diameter_m'], 'm') ** 2) * Q_(d['width_m'], 'm')).to('kg')
            if ross.get('disk_mass_kg'):
                gate.close('disk%d:mass_vs_geometry' % i, Q_(ross['disk_mass_kg'][i], 'kg'), md, rel=1e-6)
        m_disks = m_disks + md
    if 'rotor_mass_kg' in ross:
        gate.close('rotor_mass_vs_geometry', Q_(ross['rotor_mass_kg'], 'kg'), (m_shaft + m_disks).to('kg'), rel=1e-6)


BOUNDARY = {'fem_solid': _fem, 'gear_cad': _gear, 'components': _components, 'rotor_modal': _rotor}


def check_run(run_dir):
    """Key audit plus the task's boundary checks for one run folder (request.json + result.json)."""
    run_dir = Path(run_dir)
    if not available():
        return {'run': str(run_dir), 'status': 'unavailable', 'reason': 'pint not importable in this interpreter'}
    req = json.loads((run_dir / 'request.json').read_text()); res = json.loads((run_dir / 'result.json').read_text())
    keys = {'request': audit_keys(req), 'result': audit_keys(res)}
    gate = _Gate(); task = req['task']
    if task in BOUNDARY:
        BOUNDARY[task](req, res, gate)
    failed = [c['check'] for c in gate.checks if not c['passed']]
    bad_keys = keys['request']['mismatches'] + keys['result']['mismatches'] + keys['request']['unparsed'] + keys['result']['unparsed']
    status = 'checks_failed' if failed or bad_keys else 'checks_passed'
    return {'run': str(run_dir), 'task': task, 'status': status, 'pint': pint.__version__, 'key_audit': keys,
            'boundary_checks': gate.checks, 'failed_checks': failed,
            'boundary_checks_defined': task in BOUNDARY}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Pint unit audit of MechForge run folders')
    ap.add_argument('runs', nargs='+', help='run folders holding request.json and result.json')
    ap.add_argument('--out', help='write the JSON report here')
    a = ap.parse_args(argv)
    report = {'schema_version': 1, 'runs': [check_run(r) for r in a.runs]}
    report['summary'] = {'runs': len(report['runs']),
                         'failed_runs': [r['run'] for r in report['runs'] if r['status'] != 'checks_passed']}
    text = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(text)
    for r in report['runs']:
        n = len(r.get('boundary_checks', []))
        print('%-70s %-14s boundary %d checks, failed %s, key mismatches %d' % (
            r['run'], r['status'], n, r.get('failed_checks'),
            sum(len(r['key_audit'][s]['mismatches']) for s in ('request', 'result')) if 'key_audit' in r else -1))
    return 0 if not report['summary']['failed_runs'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
