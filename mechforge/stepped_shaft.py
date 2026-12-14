"""E073: checked stepped shaft and removable spacers in the archived E053 layout."""
from itertools import combinations
import json
import math
from pathlib import Path
import re

from .axial_stage import _roundtrip
from .run import digest, verify
from .shaft import search as shaft_search
from .shaft_drawing import FITS
from .stepped_shaft_screen import screen as section_screen

ROOT = Path(__file__).resolve().parents[1]
LIMITATIONS = [
    'Nominal axial placement and scoped insertion along the isolated shaft.',
    'Bearing journals and gear seat are drawn at the common nominal diameter. Actual bore tolerances '
    'and the installation process remain unspecified.',
    'The shaft calculation uses the stepped diameters and checks a minimum-span-diameter bound. '
    'Stress concentrations, fatigue, retention and torque transfer require further work.',
]


def _source(spec):
    report = (ROOT / spec['layout_report']).resolve()
    base = (ROOT / spec['transmission_run']).resolve()
    if ROOT not in report.parents or ROOT not in base.parents:
        raise ValueError('Expected source artifacts inside the repository')
    data = report.read_bytes()
    if digest(data) != spec['layout_sha256']:
        raise ValueError('Layout report SHA-256 differs from the specified input')
    recorded = json.loads(data)
    row, = [r for r in recorded['layouts'] if not r['failures']]
    assembly = (report.parent / row['file']).resolve()
    if assembly.parent != report.parent or digest(assembly.read_bytes()) != row['sha256']:
        raise ValueError('Accepted STEP differs from the recorded layout')
    if recorded['input_manifests'].keys() != {'1_stage', '2_gears', '3_hardware'}:
        raise ValueError('Expected the three archived transmission sources')
    for name, hashed in recorded['input_manifests'].items():
        folder = base / name
        if digest((folder / 'manifest.json').read_bytes()) != hashed or not verify(folder)['valid']:
            raise ValueError('Transmission source integrity failed: ' + name)
    return row, assembly, base


def _interval(item, width):
    center = item['axis_origin_m'][2] * 1000
    half = item[width] * 500
    return center - half, center + half


def _stack(items, spec, mode):
    left, right = _interval(items['shaft'], 'length_m')
    bearings = [_interval({**items[key], 'width_m': items[key]['dimensions']['width_B_m']}, 'width_m')
                for key in ('lower', 'upper')]
    (a, b), (e, f) = bearings
    c, d = _interval(items['gear'], 'face_width_m')
    nominal = items['shaft']['bore_or_shaft_m'] * 1000
    shoulder = spec['shoulder_width_mm']
    low_stop = c - shoulder if mode == 'both' else c
    if not left < a < b < low_stop <= c < d < d + shoulder < e < f < right:
        raise ValueError('Station order or shoulder width prevents the declared stack')
    if not 0 < spec['relief_diameter_mm'] < nominal < spec['spacer_bore_mm'] < spec['shoulder_diameter_mm'] <= spec['spacer_od_mm']:
        raise ValueError('Invalid diameters for shoulders, relief and spacers')
    zones = [
        ('lower_tip', left, a, spec['relief_diameter_mm']),
        ('lower_journal', a, b, nominal),
        ('lower_span', b, low_stop, spec['relief_diameter_mm']),
    ]
    if mode == 'both':
        zones.append(('lower_shoulder', low_stop, c, spec['shoulder_diameter_mm']))
    zones += [
        ('gear_seat', c, d, nominal),
        ('gear_shoulder', d, d + shoulder, spec['shoulder_diameter_mm']),
        ('upper_span', d + shoulder, e, spec['relief_diameter_mm']),
        ('upper_journal', e, f, nominal),
        ('upper_tip', f, right, spec['relief_diameter_mm']),
    ]
    return zones, {'lower': (a, b), 'upper': (e, f), 'gear': (c, d),
                   'lower_spacer': (b, low_stop), 'upper_spacer': (d + shoulder, e)}


def _entry(zones, interval, bore, side, tol):
    lo, hi = interval
    path = (zones[0][1], hi) if side == 'lower' else (lo, zones[-1][2])
    blocking = [name for name, start, end, diameter in zones
                if min(end, path[1]) - max(start, path[0]) > tol and diameter > bore + tol]
    return {'side': side, 'nominal_bore_mm': bore, 'blocking_zones': blocking, 'passable': not blocking}


def _place(cq, base, item):
    path = (base / item['source']).resolve()
    if base not in path.parents:
        raise ValueError('Component STEP leaves the source run')
    shape = cq.importers.importStep(str(path)).val()
    box = shape.BoundingBox()
    shape = shape.translate((0, 0, -(box.zmin + box.zmax)/2))
    if item['rotation_deg']:
        shape = shape.rotate((0, 0, 0), (0, 0, 1), item['rotation_deg'])
    return shape.translate(tuple(1000*v for v in item['axis_origin_m']))


def _without_shaft(cq, assembly, item, tol):
    shape = cq.importers.importStep(str(assembly)).val()
    x, y, z = (1000*v for v in item['axis_origin_m'])
    size = [1000*item['bore_or_shaft_m']] * 2 + [1000*item['length_m']]
    originals, matches = [], []
    for solid in shape.Solids():
        box = solid.BoundingBox()
        if (math.dist(solid.Center().toTuple(), [x, y, z]) <= tol
                and math.dist([box.xlen, box.ylen, box.zlen], size) <= tol
                and math.isclose(solid.Volume(), item['volume_m3']*1e9, rel_tol=1e-7)):
            matches.append(solid)
        else:
            originals.append(solid)
    if len(matches) != 1:
        raise ValueError('Could not identify the unique archived driven shaft')
    return originals


def _inner_ring(bearing, bore, tol):
    matches = []
    for solid in bearing.Solids():
        if any(f.geomType() == 'CYLINDER' and abs(2*f._geomAdaptor().Cylinder().Radius() - bore) < tol
               for f in solid.Faces()):
            matches.append(solid)
    ring, = matches
    return ring


def _planar_contact(a, b, station, tol):
    def faces(body):
        return [f for f in body.Faces() if f.geomType() == 'PLANE'
                and abs(f.BoundingBox().zmin - station) < tol and abs(f.BoundingBox().zmax - station) < tol]
    return sum(x.intersect(y).Area() for x in faces(a) for y in faces(b))


def _readback(cq, shaft, path, zones, tol):
    cq.exporters.export(shaft, str(path))
    solid = cq.importers.importStep(str(path)).val()
    actual = []
    for f in solid.Faces():
        if f.geomType() == 'CYLINDER':
            box = f.BoundingBox()
            actual.append((box.zmin, box.zmax, 2*f._geomAdaptor().Cylinder().Radius()))
    expected = sorted((lo, hi, diameter) for _, lo, hi, diameter in zones)
    volume = sum(math.pi*(d/2)**2*(hi-lo) for lo, hi, d in expected)
    passed = (solid.isValid() and len(solid.Solids()) == 1 and len(actual) == len(expected)
              and all(math.dist(a, b) < tol for a, b in zip(sorted(actual), expected))
              and math.isclose(solid.Volume(), volume, rel_tol=1e-7))
    return {'passed': passed, 'cylinders_mm': sorted(actual), 'volume_mm3': solid.Volume()}


def _overlaps(additions, originals, limit):
    failures = []
    largest = 0.
    pairs = [(a, f'E053:{i}', p, q) for a, p in additions.items() for i, q in enumerate(originals)]
    pairs.extend((a, b, additions[a], additions[b]) for a, b in combinations(additions, 2))
    for a, b, p, q in pairs:
        u, v = p.BoundingBox(), q.BoundingBox()
        if any(min(getattr(u, k+'max'), getattr(v, k+'max')) <= max(getattr(u, k+'min'), getattr(v, k+'min'))
               for k in 'xyz'):
            continue
        common = p.intersect(q).Volume()
        largest = max(largest, common)
        if common > limit:
            failures.append(a + '/' + b)
    return {'checked_pairs': len(pairs), 'max_common_mm3': largest, 'failures': failures}


def _candidate(cq, spec, items, originals, source_parts, shaft_check, layout, out):
    from .shaft_profile_dxf import write as drawing

    mode = layout['shoulder_mode']
    name = layout['id']
    spec = {**spec, 'spacer_od_mm': layout['spacer_od_mm']}
    try:
        zones, stations = _stack(items, spec, mode)
    except ValueError as exc:
        return {'id': name, 'design': layout, 'failures': ['geometry'], 'error': str(exc)}
    tol = spec['geometry_tolerance_mm']
    nominal = items['shaft']['bore_or_shaft_m'] * 1000
    entries = {name: [_entry(zones, stations[name], nominal, side, tol) for side in ('lower', 'upper')]
               for name in ('lower', 'gear', 'upper')}
    entries.update({name: [_entry(zones, stations[name], spec['spacer_bore_mm'], side, tol)]
                    for name, side in [('lower_spacer', 'lower'), ('upper_spacer', 'upper')]})
    route = [('gear', 'lower'), ('lower_spacer', 'lower'), ('lower', 'lower'),
             ('upper_spacer', 'upper'), ('upper', 'upper')]
    failures = [f'insertion:{name}' for name, side in route
                if not any(e['side'] == side and e['passable'] for e in entries[name])]
    path = out / name
    path.mkdir()
    cylinders = [cq.Solid.makeCylinder(d/2, hi-lo, (0, 0, lo)) for _, lo, hi, d in zones]
    shaft = cylinders[0].fuse(*cylinders[1:]).clean()
    readback = _readback(cq, shaft, path / 'shaft.step', zones, tol)
    if not readback['passed']:
        failures.append('shaft_step')
    drawing_check = drawing(zones, path / 'shaft.dxf', tol)
    if not drawing_check['valid']:
        failures.append('shaft_drawing')
    x, y = (1000*v for v in items['shaft']['axis_origin_m'][:2])
    parts = {'shaft': shaft.translate((x, y, 0))}
    for spacer in ('lower_spacer', 'upper_spacer'):
        lo, hi = stations[spacer]
        outer = cq.Solid.makeCylinder(spec['spacer_od_mm']/2, hi-lo, (x, y, lo))
        bore = cq.Solid.makeCylinder(spec['spacer_bore_mm']/2, hi-lo, (x, y, lo))
        parts[spacer] = outer.cut(bore)
    density = items['shaft']['density_kg_m3']
    new_parts = []
    for part_id, solid in parts.items():
        volume = solid.Volume()
        entry = {'id': part_id, 'volume_mm3': volume, 'mass_kg': volume*density*1e-9,
                 'density_assumed_kg_m3': density, 'center_mm': solid.Center().toTuple(),
                 'polar_inertia_kg_m2': solid.matrixOfInertia(solid)[2][2]*density*1e-15}
        if part_id != 'shaft':
            file = path / (part_id + '.step')
            cq.exporters.export(solid, str(file))
            copy = cq.importers.importStep(str(file)).val()
            if (not copy.isValid() or len(copy.Solids()) != 1
                    or not math.isclose(copy.Volume(), volume, rel_tol=1e-7)
                    or math.dist(copy.Center().toTuple(), entry['center_mm']) > tol):
                failures.append('spacer_step:' + part_id)
            entry['step'] = file.relative_to(out).as_posix()
        new_parts.append(entry)
    overlaps = _overlaps(parts, originals, spec['common_volume_mm3_max'])
    failures.extend('overlap:' + p for p in overlaps['failures'])
    lower_target = 'shaft' if mode == 'both' else 'gear'
    surfaces = [('lower', 'lower_spacer', stations['lower'][1]),
                ('lower_spacer', lower_target, stations['lower_spacer'][1]),
                ('gear', 'shaft', stations['gear'][1]),
                ('shaft', 'upper_spacer', stations['upper_spacer'][0]),
                ('upper_spacer', 'upper', stations['upper'][0])]
    contact_parts = {**source_parts, **parts}
    contacts = [{'parts': [a, b], 'station_mm': z,
                 'area_mm2': _planar_contact(contact_parts[a], contact_parts[b], z, tol)}
                for a, b, z in surfaces]
    failures.extend('contact:' + '/'.join(c['parts']) for c in contacts
                    if c['area_mm2'] < spec['min_contact_area_mm2'])
    assembly = _roundtrip(cq, {**{f'original_{i}': p for i, p in enumerate(originals)}, **parts},
                          path / 'assembly.step')
    if (not assembly['valid'] or assembly['relative_volume_error'] > 1e-6
            or assembly.get('max_centroid_error_mm', math.inf) > tol):
        failures.append('assembly_step')
    request = shaft_check['request']
    span_a, span_b = (sum(stations[key])/2 for key in ('lower', 'upper'))
    minimum = min(d for _, lo, hi, d in zones if min(hi, span_b) - max(lo, span_a) > tol)
    screen = shaft_search({**request, 'diameters_m': [minimum/1000]})['candidates'][0]
    stepped = section_screen(zones, (span_a, span_b), request)
    stress = stepped['peak_nominal_stress']['von_mises_pa']
    deflection = stepped['peak_deflection_m']
    if stress > request['limits']['max_von_mises_pa']:
        failures.append('shaft_screen:nominal_stress')
    if deflection > request['limits']['max_deflection_m']:
        failures.append('shaft_screen:deflection')
    # The reference uniform result samples deflection. Its numerical integration and
    # off-grid peak differ slightly from the continuous stepped solution.
    if stress > screen['peak_von_mises_pa']*(1+1e-8) or deflection > screen['peak_deflection_m'] + request['limits']['max_refinement_m']:
        failures.append('shaft_screen:minimum_diameter_comparison')
    return {'id': name, 'design': layout, 'zones_mm': zones, 'stations_mm': stations, 'insertion': entries, 'isolated_sequence': route,
            'readback': readback, 'assembly_roundtrip': assembly, 'overlaps': overlaps, 'contacts': contacts,
            'parts': new_parts, 'drawing': drawing_check, 'drawing_file': f'{name}/shaft.dxf',
            'nominal_screen': stepped, 'minimum_diameter_comparison': screen,
            'source_load_case': request, 'failures': failures,
            'shaft_step': f'{name}/shaft.step', 'assembly_step': f'{name}/assembly.step'}


def search(spec, out):
    import cadquery as cq

    expected = {'layout_report', 'layout_sha256', 'transmission_run', 'layouts', 'relief_diameter_mm',
                'shoulder_diameter_mm', 'shoulder_width_mm', 'spacer_bore_mm', 'geometry_tolerance_mm',
                'common_volume_mm3_max', 'min_contact_area_mm2'}
    if spec.keys() != expected:
        raise ValueError('Unexpected stepped shaft fields')
    layouts = spec['layouts']
    if not isinstance(layouts, list) or not 1 <= len(layouts) <= 8:
        raise ValueError('Declare 1..8 candidate layouts')
    names = set()
    for layout in layouts:
        if (not isinstance(layout, dict) or layout.keys() != {'id', 'shoulder_mode', 'spacer_od_mm'}
                or not isinstance(layout['id'], str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,39}', layout['id'])
                or layout['id'] in names or layout['shoulder_mode'] not in ('upper', 'both')
                or type(layout['spacer_od_mm']) not in (int, float)
                or not 0 < layout['spacer_od_mm'] < math.inf):
            raise ValueError('Invalid or duplicate candidate layout')
        names.add(layout['id'])
    for key in ('relief_diameter_mm', 'shoulder_diameter_mm', 'shoulder_width_mm', 'spacer_bore_mm',
                'geometry_tolerance_mm', 'common_volume_mm3_max', 'min_contact_area_mm2'):
        if type(spec[key]) not in (int, float) or not 0 < spec[key] < math.inf:
            raise ValueError('Invalid ' + key)
    row, source_step, base = _source(spec)
    items = {b['id'].removeprefix('driven_'): b for b in row['bom'] if b['id'].startswith('driven_')}
    originals = _without_shaft(cq, source_step, items['shaft'], spec['geometry_tolerance_mm'])
    nominal = items['shaft']['bore_or_shaft_m'] * 1000
    if not math.isclose(nominal, 5., abs_tol=1e-8):
        raise ValueError('The archived fit callouts apply to a 5 mm shaft')
    sources = {'gear': _place(cq, base, items['gear'])}
    for name in ('lower', 'upper'):
        sources[name] = _inner_ring(_place(cq, base, items[name]), nominal, spec['geometry_tolerance_mm'])
    rows = [_candidate(cq, spec, items, originals, sources, row['supports']['driven'], layout, out)
            for layout in layouts]
    winner = next((candidate for candidate in rows if not candidate['failures']), None)
    return {'schema_version': 1, 'backend': {'cadquery': cq.__version__}, 'source_step_sha256': row['sha256'],
            'summary': {'status': 'nominal_layout_verified' if winner else 'no_nominal_layout'},
            'winner': winner, 'candidates': rows, 'fit_callouts': FITS,
            'gear_bore_check': {'status': 'insufficient_data',
                               'bearing_seat_upper_mm': FITS['bearing_seat']['limits_mm'][1],
                               'modeled_gear_bore_mm': nominal,
                               'clearance_at_nominal_bore_mm': nominal - FITS['bearing_seat']['limits_mm'][1]},
            'limitations': LIMITATIONS}
