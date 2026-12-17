"""Materialize planar moving revolute pins and their two coaxial bores."""
import math

from .ir import _num
from .run import digest
from .support_layout import _overlap_mm3


_TOL_M = 1e-8
_FIELDS = {'a', 'b', 'pin_radius_m', 'bore_radius_m', 'boss_radius_m', 'end_projection_m',
           'pin_tolerance_m', 'bore_tolerance_m', 'alignment_upper_m', 'min_radial_gap_m',
           'deviation_upper_m', 'source'}


def validate(config):
    if not isinstance(config, list) or not config:
        raise ValueError('Declare a nonempty list of moving revolute pins')
    pairs = set()
    for row in config:
        if not isinstance(row, dict) or row.keys() != _FIELDS:
            raise ValueError('Expected pin bodies, geometry, tolerances, deviation and source')
        if any(not isinstance(row[key], str) or not row[key].strip() for key in ('a', 'b', 'source')):
            raise ValueError('Pin bodies and source require nonempty strings')
        pair = frozenset((row['a'], row['b']))
        if len(pair) != 2 or pair in pairs or 'ground' in pair:
            raise ValueError('Pin declarations require unique pairs of moving bodies')
        pairs.add(pair)
        for key in ('pin_radius_m', 'bore_radius_m', 'boss_radius_m', 'min_radial_gap_m'):
            _num(row[key], positive=True)
        for key in ('end_projection_m', 'pin_tolerance_m', 'bore_tolerance_m', 'alignment_upper_m',
                    'deviation_upper_m'):
            if _num(row[key]) < 0:
                raise ValueError('Pin tolerances, projection and displacement bounds must be nonnegative')
        if row['boss_radius_m'] <= max(row['pin_radius_m'], row['bore_radius_m']):
            raise ValueError('Pin bosses require a positive wall')


def _anchor(body, local):
    x, y, angle = body['pose']
    u, v = local
    c, s = math.cos(angle), math.sin(angle)
    return x+c*u-s*v, y+s*u+c*v


def _write_solid(out, path, solid):
    import cadquery as cq

    cq.exporters.export(solid, str(path))
    restored = cq.importers.importStep(str(path)).val()
    if (not restored.isValid() or len(restored.Solids()) != 1
            or not math.isclose(restored.Volume(), solid.Volume(), rel_tol=1e-8)
            or math.dist(restored.Center().toTuple(), solid.Center().toTuple()) > 1000*_TOL_M):
        raise RuntimeError('Joint solid did not survive STEP export')
    return restored, {'detailed_step': path.relative_to(out).as_posix(),
                      'detailed_step_sha256': digest(path.read_bytes())}


def _measured_radius(solid, point, expected):
    cylinders = []
    for face in solid.Faces():
        if face.geomType() == 'CYLINDER':
            cylinder = face._geomAdaptor().Cylinder()
            axis = cylinder.Axis()
            xy = axis.Location().X()/1000, axis.Location().Y()/1000
            radius = cylinder.Radius()/1000
            if (math.dist(xy, point) <= _TOL_M and abs(abs(axis.Direction().Z())-1) <= 1e-10
                    and abs(radius-expected) <= _TOL_M):
                cylinders.append((radius, face.Area()))
    full_area = 2*math.pi*1000*expected*solid.BoundingBox().zlen
    if not cylinders or not math.isclose(sum(area for _, area in cylinders), full_area, rel_tol=1e-6):
        raise RuntimeError('Complete coaxial joint cylinder missing after STEP readback')
    return cylinders[0][0]


def _rebuild_envelope(enclose, winner, body, original, revised, previous):
    if 'z_m' in original[0]:
        offset = original[0]['z_m']
        return enclose(winner, body, revised, _local(body, revised, offset))[0]
    z = original[0]['origin_world_m'][2]
    a, b = _local(body, original[1], z).BoundingBox(), _local(body, revised, z).BoundingBox()
    if any(getattr(b, key) < getattr(a, key)-1000*_TOL_M for key in ('xmin', 'ymin', 'zmin')) or any(
            getattr(b, key) > getattr(a, key)+1000*_TOL_M for key in ('xmax', 'ymax', 'zmax')):
        raise ValueError('A pin boss cannot enlarge an existing verified support envelope')
    return previous


def _local(body, solid, z):
    x, y, angle = body['pose']
    return solid.translate((-1000*x, -1000*y, -1000*z)).rotate((0, 0, 0), (0, 0, 1), -math.degrees(angle))


def materialize(out, folder, winner, parts, profiles, enclose):
    import cadquery as cq

    bodies = {body['id']: body for body in winner['mechanism']['bodies']}
    components = {component['id']: component['kind'] for component in winner['design']['components']}
    indices = {data['part']: i for i, (data, _, _) in enumerate(parts) if data['part'] == data['body']}
    results, additions, interfaces = [], [], {}
    for trial, profile in enumerate(profiles, 1):
        names = profile['a'], profile['b']
        matches = [(i, joint) for i, joint in enumerate(winner['mechanism']['joints'])
                   if joint['kind'] == 'revolute' and (joint['a'], joint['b']) == names]
        if len(matches) != 1 or any(name not in indices for name in names):
            raise ValueError('A pin must identify a unique directed revolute joint between materialized bodies')
        joint_index, joint = matches[0]
        point = _anchor(bodies[names[0]], joint['anchor_a_m'])
        if math.dist(point, _anchor(bodies[names[1]], joint['anchor_b_m'])) > _TOL_M:
            raise ValueError('The initial joint anchors do not coincide')
        box_a, box_b = [parts[indices[name]][1].BoundingBox() for name in names]
        low = min(box_a.zmin, box_b.zmin)-1000*profile['end_projection_m']
        high = max(box_a.zmax, box_b.zmax)+1000*profile['end_projection_m']
        xy = tuple(1000*coordinate for coordinate in point)
        pin_id = f'joint:{joint_index}:pin'
        pin = cq.Solid.makeCylinder(1000*profile['pin_radius_m'], high-low, cq.Vector(*xy, low))
        pin, provenance = _write_solid(out, folder / f'pin-{trial:02d}.step', pin)
        radius = _measured_radius(pin, point, profile['pin_radius_m'])
        carrier = names[1] if components[names[1]] == 'slider' else names[0]
        origin = parts[indices[carrier]][0]
        z = origin['z_m'] if 'z_m' in origin else origin['origin_world_m'][2]
        swept, method = enclose(winner, bodies[carrier], pin, _local(bodies[carrier], pin, z))
        additions.append(({'part': pin_id, 'body': carrier, 'method': method,
                           'source_step': provenance['detailed_step'],
                           'source_step_sha256': provenance['detailed_step_sha256'],
                           'deviation_upper_m': profile['deviation_upper_m']}, pin, swept))
        bores = []
        for name, box, suffix in zip(names, (box_a, box_b), ('a', 'b')):
            idx = indices[name]
            original = parts[idx]
            data, shape, envelope = original
            boss = cq.Solid.makeCylinder(1000*profile['boss_radius_m'], box.zlen, cq.Vector(*xy, box.zmin))
            cutter = cq.Solid.makeCylinder(1000*profile['bore_radius_m'], box.zlen+2., cq.Vector(*xy, box.zmin-1.))
            revised = shape.fuse(boss).cut(cutter).clean()
            if not revised.isValid() or len(revised.Solids()) != 1:
                raise RuntimeError('Boss and bore must produce one joined solid')
            revised, step = _write_solid(out, folder / f'bore-{trial:02d}-{suffix}.step', revised)
            bores.append({'body': name, 'volume_change_mm3': revised.Volume()-shape.Volume()})
            parts[idx] = ({**data, **step}, revised, _rebuild_envelope(enclose, winner, bodies[name],
                                                                     original, revised, envelope))
        results.append({'joint': joint_index, 'pin': pin_id, 'radius_m': radius, 'length_m': (high-low)/1000,
                        'initial_anchor_world_m': point, 'bores': bores})
    for profile, result, (_, pin, _) in zip(profiles, results, additions):
        for bore in result['bores']:
            name = bore['body']
            data, revised, _ = parts[indices[name]]
            bore_radius = _measured_radius(revised, result['initial_anchor_world_m'], profile['bore_radius_m'])
            tolerance = profile['pin_tolerance_m']+profile['bore_tolerance_m']+profile['alignment_upper_m']
            fit = bore_radius-result['radius_m']-tolerance-_TOL_M
            overlap = _overlap_mm3(pin, revised)
            state = 'failed' if overlap > 0 else 'verified' if fit >= profile['min_radial_gap_m'] else 'verification_pending'
            bore.update(detailed_step=data['detailed_step'], detailed_step_sha256=data['detailed_step_sha256'],
                        bore_radius_m=bore_radius, radial_gap_lower_m=fit, initial_overlap_mm3=overlap, status=state)
            interfaces[frozenset((name, result['pin']))] = 'intended_pin_contact' if state == 'verified' else state
    parts.extend(additions)
    return results, interfaces
