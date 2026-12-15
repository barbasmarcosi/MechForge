"""E074: find a nominal axial installation order for the verified E073 gear stage."""
from graphlib import CycleError, TopologicalSorter
import json
import math
from zipfile import ZipFile

from .axial_stage import _roundtrip, _solid_data
from .run import digest
from .stepped_shaft import ROOT, _place, _source

LIMITATIONS = [
    'Rigid, coaxial translation only, with the two gear phases fixed at the archived pose.',
    'The overlap bounds apply to nominal CAD solids. Bore tolerances, retainers, housing, tools '
    'and handling space require separate evidence.',
    'An intersecting envelope without an exact collision witness remains unresolved.',
]


def _archive(spec, out, cq):
    archive = (ROOT / spec['stepped_archive']).resolve()
    if ROOT not in archive.parents or archive.suffix != '.zip' or digest(archive.read_bytes()) != spec['archive_sha256']:
        raise ValueError('Expected the pinned stepped shaft archive inside the repository')
    with ZipFile(archive) as source:
        manifest = json.loads(source.read('manifest.json'))
        hashes = manifest['artifacts_sha256']
        names = source.namelist()
        if (manifest['task'] != 'stepped_shaft' or manifest['status'] != 'nominal_layout_verified'
                or len(names) != len(hashes) + 1 or set(names) != hashes.keys() | {'manifest.json'}):
            raise ValueError('Expected an intact, nominally verified stepped shaft run')
        for name, hashed in hashes.items():
            if digest(source.read(name)) != hashed:
                raise ValueError('Invalid archived artifact: ' + name)
        request = json.loads(source.read('request.json'))['spec']
        result = json.loads(source.read('result.json'))
        selected = result['winner']
        row, source_step, base = _source(request)
        if digest(source_step.read_bytes()) != result['source_step_sha256']:
            raise ValueError('Unexpected transmission layout in the stepped archive')
        items = {item['id']: item for item in row['bom']}
        parts = {name: _place(cq, base, item) for name, item in items.items() if not name.endswith('_shaft')}
        driver = items['driver_shaft']
        x, y, z = [1000*v for v in driver['axis_origin_m']]
        length = driver['length_m'] * 1000
        parts['driver_shaft'] = cq.Solid.makeCylinder(driver['bore_or_shaft_m']*500, length, (x, y, z-length/2))
        files = {p['id']: p['step'] for p in selected['parts'] if p['id'] != 'shaft'}
        files['shaft'] = selected['shaft_step']
        x, y = [1000*v for v in items['driven_shaft']['axis_origin_m'][:2]]
        for name in ('shaft', 'lower_spacer', 'upper_spacer'):
            path = out / (name + '.step')
            path.write_bytes(source.read(files[name]))
            shape = cq.importers.importStep(str(path)).val()
            parts['driven_' + name] = shape.translate((x, y, 0.)) if name == 'shaft' else shape
        placed = out / 'source_assembly.step'
        placed.write_bytes(source.read(selected['assembly_step']))
    _check_reconstruction(cq, parts, placed, spec['position_tol_mm'])
    return parts, items, selected, result['gear_bore_check']


def _check_reconstruction(cq, parts, path, tol):
    shape = cq.importers.importStep(str(path)).val()
    archived = _solid_data(shape)
    reconstructed = [row for part in parts.values() for row in _solid_data(part)]
    if not shape.isValid() or not all(p.isValid() for p in parts.values()) or len(archived) != len(reconstructed):
        raise ValueError('Reconstructed stage has a different solid count')
    for center, volume in reconstructed:
        closest = min(archived, key=lambda v: (math.dist(center, v[0]), abs(volume-v[1])))
        if math.dist(center, closest[0]) > tol or not math.isclose(volume, closest[1], rel_tol=1e-6):
            raise ValueError('Reconstructed component disagrees with the accepted stage STEP')
        archived.remove(closest)


def _volume(a, b):
    x, y = a.BoundingBox(), b.BoundingBox()
    if any(min(getattr(x, k+'max'), getattr(y, k+'max')) <= max(getattr(x, k+'min'), getattr(y, k+'min'))
           for k in 'xyz'):
        return 0.
    volume = a.intersect(b).Volume()
    if not math.isfinite(volume) or volume < 0:
        raise ValueError('Invalid common volume')
    return volume


def _sweep(cq, part, start, axis, radius, prism, tol):
    """Conservative translational envelope and uncovered volume of its base."""
    bounds = part.BoundingBox()
    height = bounds.zlen
    travel = abs(start)
    if prism:
        cap, = [f for f in part.Faces() if f.geomType() == 'PLANE'
                and abs(f.BoundingBox().zmin-bounds.zmin) <= tol
                and abs(f.BoundingBox().zmax-bounds.zmin) <= tol]

        def extrude(length, shift):
            profile = cap.translate((0, 0, shift))
            return cq.Solid.extrudeLinear(profile.outerWire(), profile.innerWires(), (0, 0, length))

        base = extrude(height, 0.)
        swept = extrude(height+travel, min(0., start))
        method = 'axially extruded gear end face'
    else:
        x, y = axis
        base = cq.Solid.makeCylinder(radius, height, (x, y, bounds.zmin))
        swept = cq.Solid.makeCylinder(radius, height+travel, (x, y, bounds.zmin+min(0., start)))
        method = 'axial cylinder envelope'
    missing = part.cut(base).Volume()
    if not swept.isValid() or not math.isfinite(missing) or missing < 0:
        raise ValueError('Invalid translational enclosure')
    return swept, missing, method


def _classify(moving, obstacle, sweep, missing, start, limit):
    overlap = _volume(sweep, obstacle)
    bound = overlap + missing
    answer = {'status': 'clear', 'sweep_common_mm3': overlap, 'bound_mm3': bound}
    if bound <= limit:
        return answer
    za = moving.BoundingBox().center.z
    b = obstacle.BoundingBox()
    targets = [b.center.z, (b.zmin+b.center.z)/2, (b.center.z+b.zmax)/2, b.zmin, b.zmax]
    lo, hi = sorted((0., start))
    for delta in dict.fromkeys(max(lo, min(hi, z-za)) for z in targets):
        common = _volume(moving.translate((0, 0, delta)), obstacle)
        if common > limit:
            return {**answer, 'status': 'collision', 'witness_translation_mm': delta, 'witness_common_mm3': common}
    return {**answer, 'status': 'unresolved'}


def _plan(routes, checks, trial_order):
    blocking = {name: set() for name in routes}
    index = {name: i for i, name in enumerate(trial_order)}
    violations = []
    for check in checks:
        a, b = check['moving'], check['obstacle']
        if check['status'] != 'clear':
            # Inserting a needs b absent, so a is a prerequisite of b.
            blocking[b].add(a)
            if index[b] < index[a]:
                violations.append(check)
    try:
        order = list(TopologicalSorter({name: sorted(before) for name, before in blocking.items()}).static_order())
    except CycleError as exc:
        return [], exc.args[1], violations
    return order, [], violations


def _witness(cq, parts, violations, out):
    collisions = [c for c in violations if c['status'] == 'collision']
    if not collisions:
        return None
    record = max(collisions, key=lambda c: c['witness_common_mm3'])
    translated = parts[record['moving']].translate((0, 0, record['witness_translation_mm']))
    obstacle = parts[record['obstacle']]
    path = out / 'obstruction.step'
    cq.exporters.export(cq.Compound.makeCompound([*translated.Solids(), *obstacle.Solids()]), str(path))
    return {**record, 'step': path.name}


def _report(out, status, setup, order, paths, violations, witness):
    lines = ['# Nominal axial installation', '', f'Outcome `{status}`', '',
             'Both shafts are positioned on the archived axes before installing the mobile parts.', '']
    if order:
        lines += ['| Step | Part | Axial entry |', '|---|---|---|']
        lines += [f"| {i} | `{name}` | {paths[name]['side']} |" for i, name in enumerate(order, 1)]
    count = len(violations)
    noun = 'pair check blocks' if count == 1 else 'pair checks block'
    lines += ['', f'{count} {noun} the declared trial order.']
    if witness:
        lines += ['', f"The largest measured trial obstruction is {witness['witness_common_mm3']:.6g} mm³ "
                  f"between `{witness['moving']}` and `{witness['obstacle']}`. "
                  f"[STEP witness]({witness['step']})"]
    lines += ['', f'{setup} shaft checks passed.', '', '## Scope', '', *(f'- {line}' for line in LIMITATIONS), '']
    (out / 'assembly.md').write_text('\n'.join(lines), encoding='utf-8')


def search(spec, out):
    return evaluate(spec, out)


def _shift_driven(parts, items, center_distance_m, tol, out, cq):
    driver, driven = (items[a+'_shaft']['axis_origin_m'] for a in ('driver', 'driven'))
    if abs(driver[1]-driven[1]) > tol/1000 or driven[0] <= driver[0]:
        raise ValueError('Archived shafts must be laid out along positive X')
    delta_m = center_distance_m - (driven[0]-driver[0])
    for name in parts:
        if name.startswith('driven_'):
            parts[name] = parts[name].translate((1000*delta_m, 0., 0.))
    items['driven_shaft']['axis_origin_m'] = [driven[0] + delta_m, *driven[1:]]
    file = out / 'adjusted_assembly.step'
    check = _roundtrip(cq, parts, file)
    if (not check['valid'] or check.get('max_centroid_error_mm', math.inf) > tol
            or check['relative_volume_error'] > 1e-6):
        raise ValueError('Adjusted assembly STEP failed roundtrip')
    return {'step': file.name, 'roundtrip': check, 'center_distance_m': center_distance_m,
            'driven_axis_translation_mm': [1000*delta_m, 0., 0.]}


def evaluate(spec, out, *, center_distance_m=None):
    import cadquery as cq

    fields = {'stepped_archive', 'archive_sha256', 'routes', 'trial_order',
              'start_clearance_mm', 'position_tol_mm', 'common_volume_mm3_max'}
    if spec.keys() != fields:
        raise ValueError('Unexpected axial installation fields')
    for key in ('start_clearance_mm', 'position_tol_mm', 'common_volume_mm3_max'):
        if type(spec[key]) not in (int, float) or not 0 < spec[key] < math.inf:
            raise ValueError('Invalid ' + key)
    parts, items, selected, gear_bore_check = _archive(spec, out, cq)
    mobile = parts.keys() - {'driver_shaft', 'driven_shaft'}
    routes, trial_order = spec['routes'], spec['trial_order']
    if (not isinstance(routes, dict) or routes.keys() != mobile
            or any(side not in ('lower', 'upper') for side in routes.values())
            or not isinstance(trial_order, list) or set(trial_order) != mobile or len(trial_order) != len(mobile)):
        raise ValueError('Declare one insertion side and a complete trial order for the mobile parts')
    limit, tol = spec['common_volume_mm3_max'], spec['position_tol_mm']
    shifted = None if center_distance_m is None else _shift_driven(parts, items, center_distance_m, tol, out, cq)
    low = min(p.BoundingBox().zmin for p in parts.values()) - spec['start_clearance_mm']
    high = max(p.BoundingBox().zmax for p in parts.values()) + spec['start_clearance_mm']
    axes = {side: tuple(1000*v for v in items[side+'_shaft']['axis_origin_m'][:2]) for side in ('driver', 'driven')}
    own = {name: {e['side']: e for e in entries} for name, entries in selected['insertion'].items()}
    checks, shaft_checks, paths = [], [], {}
    for name, side in routes.items():
        axle, role = name.split('_', 1)
        moving = parts[name]
        box = moving.BoundingBox()
        start = low-box.zmax if side == 'lower' else high-box.zmin
        radius = items[name]['dimensions']['outer_D_m']*500 if role in ('lower', 'upper') else selected['design']['spacer_od_mm']/2
        swept, missing, method = _sweep(cq, moving, start, axes[axle], radius, role == 'gear', tol)
        paths[name] = {'side': side, 'start_translation_mm': start, 'enclosure': method,
                       'uncovered_volume_mm3': missing}
        if axle == 'driven':
            allowed = own[role].get(side, {}).get('passable', False)
        else:
            allowed = math.isclose(items[name]['bore_or_shaft_m'], items['driver_shaft']['bore_or_shaft_m'])
        other_shaft = 'driven_shaft' if axle == 'driver' else 'driver_shaft'
        shaft_checks.append({'moving': name, 'obstacle': axle+'_shaft', 'status': 'clear' if allowed else 'unresolved',
                             'basis': 'matched uniform bore or recorded E073 journal route'})
        shaft_checks.append({'moving': name, 'obstacle': other_shaft,
                             **_classify(moving, parts[other_shaft], swept, missing, start, limit)})
        for obstacle in sorted(routes.keys() - {name}):
            checks.append({'moving': name, 'obstacle': obstacle,
                           **_classify(moving, parts[obstacle], swept, missing, start, limit)})
    moving = parts['driven_shaft']
    start = low-moving.BoundingBox().zmax
    radius = max(z[3] for z in selected['zones_mm'])/2
    swept, missing, _ = _sweep(cq, moving, start, axes['driven'], radius, False, tol)
    shaft_checks.append({'moving': 'driven_shaft', 'obstacle': 'driver_shaft',
                         **_classify(moving, parts['driver_shaft'], swept, missing, start, limit)})
    order, cycle, violations = _plan(routes, checks, trial_order)
    verified = bool(order and all(c['status'] == 'clear' for c in shaft_checks))
    if verified:
        status = 'nominal_sequence_verified'
        index = {name: i for i, name in enumerate(order)}
        used = [c for c in checks if index[c['obstacle']] < index[c['moving']]]
        assert all(c['status'] == 'clear' for c in used)
    else:
        status = 'sequence_unresolved'
        used = []
    witness = _witness(cq, parts, violations, out)
    _report(out, status, sum(c['status'] == 'clear' for c in shaft_checks),
            order if verified else [], paths, violations, witness)
    return {'schema_version': 1, 'backend': {'cadquery': cq.__version__},
            'summary': {'status': status, 'confirmed_moving_pair_checks': len(used),
                        'max_moving_overlap_bound_mm3': max((c['bound_mm3'] for c in used), default=None)},
            'prepositioned_shafts': ['driver_shaft', 'driven_shaft'], 'order': order if verified else None,
            'precedence_cycle': cycle, 'shaft_checks': shaft_checks, 'paths': paths, 'pair_checks': checks,
            'trial_order': trial_order, 'trial_violations': violations, 'witness': witness,
            'gear_bore_check': gear_bore_check,
            'adjusted_assembly': shifted,
            'report': 'assembly.md', 'limitations': LIMITATIONS}
