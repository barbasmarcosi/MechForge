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


def validate_config(config):
    if not isinstance(config, dict) or config.keys() != {'offsets_z_m', 'min_gap_m'}:
        raise ValueError('Declare support axial offsets and a positive minimum separation')
    _num(config['min_gap_m'], True)
    offsets = config['offsets_z_m']
    if not isinstance(offsets, dict) or len(offsets) < 2 or any(type(key) is not str or not key.strip() for key in offsets):
        raise ValueError('Declare an axial offset for each of at least two support bodies')
    for value in offsets.values():
        _num(value)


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


def _groups(out, prerequisites, offsets):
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
            if body in used or body not in offsets or row['status'] != 'verified':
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
            translation = [1000*origin[0], 1000*origin[1], 1000*(origin[2]+offsets[body])]
            items = [(body, moving, shifts), *((part['id'], part['step'], None) for part in fixed)]
            for name, path, travel in items:
                shape, envelope, sha256 = _read(out, path, shift=travel)
                metadata = {'part': name, 'body': body, 'source_step': path, 'source_step_sha256': sha256,
                            'origin_world_m': [value/1000 for value in translation],
                            'orientation_rad': math.radians(angle), 'translation_range_from_initial_mm': travel}
                parts.append((metadata, shape.rotate((0, 0, 0), (0, 0, 1), angle).translate(translation),
                              envelope.rotate((0, 0, 0), (0, 0, 1), angle).translate(translation)))
    if used != offsets.keys():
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


def _pair(left, right, minimum):
    a, shape_a, swept_a = left
    b, shape_b, swept_b = right
    initial = shape_a.distance(shape_b)/1000
    envelope = swept_a.distance(swept_b)/1000
    lower = max(0., envelope-_READBACK_M)
    if initial+_READBACK_M < minimum:
        status = 'failed'
    elif lower >= minimum:
        status = 'verified'
    else:
        status = 'verification_pending'
    return {'parts': [a['part'], b['part']], 'status': status, 'initial_distance_m': initial,
            'initial_overlap_mm3': shape_a.intersect(shape_b).Volume() if initial <= _READBACK_M else 0.,
            'continuous_distance_lower_bound_m': lower}


def analyze(out, config, prerequisites):
    parts, sources = _groups(out, prerequisites, config['offsets_z_m'])
    folder = out / 'support-layout'
    folder.mkdir()
    path = _readback(folder, parts)
    pairs = [_pair(left, right, config['min_gap_m']) for left, right in itertools.combinations(parts, 2)
             if left[0]['body'] != right[0]['body']]
    statuses = {row['status'] for row in pairs}
    status = next((state for state in ('failed', 'verification_pending') if state in statuses), 'verified')
    report = {'schema_version': 1, 'status': status, 'minimum_gap_m': config['min_gap_m'],
              'parts': [data for data, _, _ in parts], 'pairs': pairs,
              'sources_sha256': sources, 'assembly_step': path.relative_to(out).as_posix(),
              'readback_allowance_m': _READBACK_M, 'limitations': LIMITATIONS}
    result = folder / 'result.json'
    result.write_bytes(canonical(report))
    return status, result.relative_to(out).as_posix()
