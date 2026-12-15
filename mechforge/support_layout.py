"""Common-frame nominal layout and continuous bounds between support groups."""
import itertools
import json
import math

from .ir import _num
from .run import canonical, digest


_READBACK_M = 1e-8
LIMITATIONS = [
    'Proves separation between reported materialized support groups under nominal motion.',
    'Axisymmetric spindles occupy an invariant volume. A swept bounding solid encloses each translating body.',
    'A close swept envelope is unresolved unless an actual assembled-pose violation is measured.',
    'Axial mounting offsets are declared, with no fasteners, transmission teeth or unstaged machine solids.',
]


class LayoutBudgetError(ValueError):
    """The declared finite grid exceeds the candidate budget."""


def validate_config(config):
    _options(config)


def _options(config):
    fixed_fields = {'offsets_z_m', 'min_gap_m'}
    search_fields = {'offset_options_z_m', 'min_gap_m', 'max_candidates', 'objective'}
    if not isinstance(config, dict) or config.keys() not in (fixed_fields, search_fields):
        raise ValueError('Declare fixed offsets or a bounded axial grid and a minimum separation')
    _num(config['min_gap_m'], True)
    searching = config.keys() == search_fields
    offsets = config['offset_options_z_m' if searching else 'offsets_z_m']
    if not isinstance(offsets, dict) or len(offsets) < 2 or any(type(key) is not str or not key.strip() for key in offsets):
        raise ValueError('Declare an axial offset for each of at least two support bodies')
    if not searching:
        return {key: (_num(value),) for key, value in sorted(offsets.items())}
    if config['objective'] != 'min_axial_span':
        raise ValueError('Declare min_axial_span for an axial layout search')
    budget = config['max_candidates']
    if type(budget) is not int or not 1 <= budget <= 32:
        raise ValueError('Layout budget must be in 1..32')
    options = {}
    for key, values in sorted(offsets.items()):
        if not isinstance(values, list) or not values:
            raise ValueError('Declare at least one axial offset per support body')
        converted = tuple(_num(value) for value in values)
        if len(converted) != len(set(converted)):
            raise ValueError('Axial offsets for each body must be distinct')
        options[key] = converted
    if math.prod(map(len, options.values())) > budget:
        raise LayoutBudgetError('The declared support layout grid exceeds max_candidates')
    return options


def _read(out, source, *, shift=None):
    import cadquery as cq

    path = out / source
    shape = cq.importers.importStep(str(path)).val()
    if not shape.isValid() or len(shape.Solids()) != 1:
        raise RuntimeError('Expected one valid solid in a support part')
    envelope = shape
    if shift is not None:
        low, high = shift
        bb = shape.BoundingBox()
        envelope = (cq.Workplane('XY').box(bb.xlen+(high-low), bb.ylen, bb.zlen).val()
                    .translate((bb.center.x+(low+high)/2, bb.center.y, bb.center.z)))
    return shape, envelope, digest(path.read_bytes())


def _groups(out, prerequisites, body_ids):
    parts = []
    sources = {}
    used = set()
    for stage in prerequisites:
        path = stage['evidence']
        raw = (out / path).read_bytes()
        sources[path] = digest(raw)
        result = json.loads(raw)
        is_linear = stage['stage'] == 'linear_guides'
        for row in result['guides' if is_linear else 'supports']:
            body = row['body']
            if body in used or body not in body_ids or row['status'] != 'verified':
                raise ValueError('Each verified support body requires exactly one own layout offset')
            used.add(body)
            if is_linear:
                origin = row['frame']['origin_world_m']
                axis = row['frame']['axis_world']
                angle = math.degrees(math.atan2(axis[1], axis[0]))
                shifts = tuple(1000*(s-row['initial_station_m']) for s in row['travel_guide_m'])
                moving, fixed = row['moving_local_step'], row['rail_parts']
            else:
                origin = row['origin_world_m']
                angle = 0.
                shifts = None
                moving, fixed = row['spindle_local_step'], row['sleeves']
            translation = [1000*coordinate for coordinate in origin]
            items = [(body, moving, shifts), *((part['id'], part['step'], None) for part in fixed)]
            for name, path, travel in items:
                shape, envelope, sha256 = _read(out, path, shift=travel)
                metadata = {'part': name, 'body': body, 'source_step': path, 'source_step_sha256': sha256,
                            'origin_world_m': [value/1000 for value in translation],
                            'orientation_rad': math.radians(angle), 'translation_range_from_initial_mm': travel}
                parts.append((metadata, shape.rotate((0, 0, 0), (0, 0, 1), angle).translate(translation),
                              envelope.rotate((0, 0, 0), (0, 0, 1), angle).translate(translation)))
    if used != set(body_ids):
        raise ValueError('Layout offsets must identify exactly the materialized support bodies')
    return parts, sources


def _readback(folder, parts):
    import cadquery as cq

    path = folder / 'assembly.step'
    cq.exporters.export(cq.Compound.makeCompound([shape for _, shape, _ in parts]), str(path))
    restored = cq.importers.importStep(str(path)).val()
    unmatched = list(restored.Solids())
    if not restored.isValid() or len(unmatched) != len(parts):
        raise RuntimeError('Common-frame assembly did not re-import with all support solids')
    for _, reference, _ in parts:
        match = next((item for item in unmatched
                      if math.dist(item.Center().toTuple(), reference.Center().toTuple()) <= 1000*_READBACK_M
                      and math.isclose(item.Volume(), reference.Volume(), rel_tol=1e-8)), None)
        if match is None:
            raise RuntimeError('Support solid placement or volume changed in STEP')
        unmatched.remove(match)
    return path


def _overlap_mm3(left, right):
    a, b = left.BoundingBox(), right.BoundingBox()
    if any(getattr(a, axis+'max') <= getattr(b, axis+'min')
           or getattr(b, axis+'max') <= getattr(a, axis+'min') for axis in 'xyz'):
        return 0.
    return left.intersect(right).Volume()


def _pair(left, right, minimum):
    a, shape_a, swept_a = left
    b, shape_b, swept_b = right
    overlap = _overlap_mm3(shape_a, shape_b)
    initial = 0. if overlap > 0 else shape_a.distance(shape_b)/1000
    envelope = 0. if _overlap_mm3(swept_a, swept_b) > 0 else swept_a.distance(swept_b)/1000
    lower = max(0., envelope-_READBACK_M)
    if initial+_READBACK_M < minimum:
        status = 'failed'
    elif lower >= minimum:
        status = 'verified'
    else:
        status = 'verification_pending'
    return {'parts': [a['part'], b['part']], 'status': status, 'initial_distance_m': initial,
            'initial_overlap_mm3': overlap, 'continuous_distance_lower_bound_m': lower}


def _place(parts, offsets):
    placed = []
    for metadata, shape, envelope in parts:
        origin = metadata['origin_world_m']
        offset = offsets[metadata['body']]
        translation = (0., 0., 1000*offset)
        placed.append(({**metadata, 'origin_world_m': [*origin[:2], origin[2]+offset]},
                       shape.translate(translation), envelope.translate(translation)))
    return placed


def _evaluate(out, folder, parts, offsets, minimum, *, report_span):
    folder.mkdir()
    path = _readback(folder, parts)
    pairs = [_pair(left, right, minimum) for left, right in itertools.combinations(parts, 2)
             if left[0]['body'] != right[0]['body']]
    statuses = {row['status'] for row in pairs}
    status = next((state for state in ('failed', 'verification_pending') if state in statuses), 'verified')
    result = {'status': status, 'parts': [data for data, _, _ in parts],
              'pairs': pairs, 'assembly_step': path.relative_to(out).as_posix()}
    if report_span:
        bounds = [envelope.BoundingBox() for _, _, envelope in parts]
        result.update(offsets_z_m=offsets, axial_span_m=(max(b.zmax for b in bounds)-min(b.zmin for b in bounds))/1000)
    return result


def analyze(out, config, prerequisites):
    options = _options(config)
    parts, sources = _groups(out, prerequisites, options)
    folder = out / 'support-layout'
    minimum = config['min_gap_m']
    report = {'schema_version': 1, 'minimum_gap_m': minimum, 'sources_sha256': sources,
              'readback_allowance_m': _READBACK_M, 'limitations': LIMITATIONS}
    if 'offset_options_z_m' not in config:
        offsets = {body: values[0] for body, values in options.items()}
        report.update(_evaluate(out, folder, _place(parts, offsets), offsets, minimum, report_span=False))
    else:
        folder.mkdir()
        candidates = []
        for index, values in enumerate(itertools.product(*options.values()), start=1):
            offsets = dict(zip(options, values))
            row = _evaluate(out, folder / f'layout-{index:02d}', _place(parts, offsets), offsets,
                            minimum, report_span=True)
            candidates.append({'rank': index, **row})
        winner = min((row for row in candidates if row['status'] == 'verified'),
                     key=lambda row: (row['axial_span_m'], row['rank']), default=None)
        statuses = {row['status'] for row in candidates}
        status = ('verified' if winner else
                  'verification_pending' if 'verification_pending' in statuses else 'failed')
        report.update(status=status, objective=config['objective'], candidates=candidates, winner=winner)
    path = folder / 'result.json'
    path.write_bytes(canonical(report))
    return report['status'], path.relative_to(out).as_posix()
