"""Materialize a crank pin working inside a centered typed yoke slot."""
import math

from .ir import _num
from .joint_pins import _anchor, _local, _measured_radius, _write_solid
from .support_layout import _overlap_mm3


_READBACK_M = 1e-8
_FIELDS = {'yoke', 'crank', 'radius_m', 'projection_m', 'fit_allowance_m',
           'deviation_upper_m', 'min_side_gap_m', 'min_end_gap_m', 'min_engagement_m', 'source'}


def validate(config):
    if not isinstance(config, list) or not config:
        raise ValueError('Declare at least one yoke pin')
    seen = set()
    for row in config:
        if not isinstance(row, dict) or row.keys() != _FIELDS:
            raise ValueError('Expected yoke pin dimensions, fit bounds and source')
        if any(not isinstance(row[key], str) or not row[key].strip() for key in ('yoke', 'crank', 'source')):
            raise ValueError('Yoke pin identities and source are required')
        key = row['yoke'], row['crank']
        if key in seen or key[0] == key[1]:
            raise ValueError('Declare distinct yoke pin joints')
        seen.add(key)
        for field in ('radius_m', 'min_side_gap_m', 'min_end_gap_m', 'min_engagement_m'):
            _num(row[field], positive=True)
        for field in ('projection_m', 'fit_allowance_m', 'deviation_upper_m'):
            if _num(row[field]) < 0:
                raise ValueError('Projection and displacement allowances must be nonnegative')


def _half_extents(slot):
    """Measure the four interior faces in the yoke design frame."""
    box = slot.BoundingBox()
    faces = [f for f in slot.Faces() if f.geomType() == 'PLANE'
             and abs(f.BoundingBox().zlen-box.zlen) < 1000*_READBACK_M]
    offsets = []
    for axis in ('x', 'y'):
        dimension = getattr(box, axis+'len')
        walls = sorted(getattr(face.Center(), axis)/1000 for face in faces
                       if getattr(face.BoundingBox(), axis+'len') < 1000*_READBACK_M
                       and 1000*_READBACK_M < abs(getattr(face.Center(), axis)) < dimension/2-1000*_READBACK_M)
        if len(walls) != 2 or walls[0] >= 0 or walls[-1] <= 0:
            raise RuntimeError('Rectangular internal slot faces missing after STEP readback')
        offsets.append(min(abs(value) for value in walls))
    return offsets


def _z(data):
    return data['z_m'] if 'z_m' in data else data['origin_world_m'][2]


def materialize(out, folder, winner, parts, profiles, enclose):
    import cadquery as cq

    by_name = {data['part']: (data, shape) for data, shape, _ in parts if data['part'] == data['body']}
    bodies = {body['id']: body for body in winner['mechanism']['bodies']}
    outputs = {row['id']: row for row in winner['outputs'] if row.get('kind') == 'yoke'}
    results, contacts = [], {}
    for profile in profiles:
        name, crank = profile['yoke'], profile['crank']
        output = outputs.get(name)
        joints = [(i, j) for i, j in enumerate(winner['mechanism']['joints'])
                  if (j['kind'], j['a'], j['b']) == ('point_on_line', name, crank)]
        if output is None or output['crank'] != crank or len(joints) != 1:
            raise ValueError('A slot pin must identify a centered yoke and its driving crank')
        index, joint = joints[0]
        yoke_data, yoke = by_name[name]
        crank_data, carrier = by_name[crank]
        yoke_box, crank_box = yoke.BoundingBox(), carrier.BoundingBox()
        if crank_box.zmax <= yoke_box.zmin:
            low, high = crank_box.zmax, yoke_box.zmax+1000*profile['projection_m']
        elif crank_box.zmin >= yoke_box.zmax:
            low, high = yoke_box.zmin-1000*profile['projection_m'], crank_box.zmin
        else:
            raise ValueError('Slot pin requires disjoint crank and yoke axial intervals')
        local_yoke = _local(bodies[name], yoke, _z(yoke_data))
        width, length = _half_extents(local_yoke)
        anchor = _anchor(bodies[crank], joint['anchor_b_m'])
        pin_id = f'joint:{index}:slot-pin'
        solid = cq.Solid.makeCylinder(1000*profile['radius_m'], high-low,
                                      cq.Vector(1000*anchor[0], 1000*anchor[1], low))
        solid, step = _write_solid(out, folder/f'slot-pin-{index:02d}.step', solid)
        radius = _measured_radius(solid, anchor, profile['radius_m'])
        allowance = profile['fit_allowance_m']+_READBACK_M
        side = width-radius
        end = length-output['radius_m']-radius
        engagement = min(high, yoke_box.zmax)-max(low, yoke_box.zmin)
        engagement = engagement/1000-allowance
        overlap = _overlap_mm3(solid, yoke)
        status = 'verified'
        if overlap > 0 or min(side, end) < -_READBACK_M:
            status = 'failed'
        elif (side-allowance < profile['min_side_gap_m'] or end-allowance < profile['min_end_gap_m']
              or engagement < profile['min_engagement_m']):
            status = 'verification_pending'
        carrier_overlap = _overlap_mm3(solid, carrier)
        carrier_status = 'failed' if carrier_overlap > 0 else 'intended_pin_contact'
        contacts[frozenset((pin_id, name))] = 'intended_pin_contact' if status == 'verified' else status
        contacts[frozenset((pin_id, crank))] = carrier_status
        swept, method = enclose(winner, bodies[crank], solid, _local(bodies[crank], solid, _z(crank_data)))
        parts.append(({'part': pin_id, 'body': crank, 'method': method,
                       'source_step': step['detailed_step'], 'source_step_sha256': step['detailed_step_sha256'],
                       'deviation_upper_m': profile['deviation_upper_m']}, solid, swept))
        results.append({'joint': index, 'pin': pin_id, 'profile': profile, 'status': status,
                        'slot_half_width_m': width, 'slot_half_length_m': length,
                        'pin_radius_m': radius, 'nominal_half_travel_m': output['radius_m'],
                        'side_gap_lower_m': side-allowance, 'end_gap_lower_m': end-allowance,
                        'axial_engagement_lower_m': engagement, 'initial_overlap_mm3': overlap,
                        'carrier_overlap_mm3': carrier_overlap})
    return results, contacts
