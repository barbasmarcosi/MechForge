"""Conditional whole-package clearance for the supported typed planar solids."""
import itertools
import json
import math

from .ir import _num
from .joint_pins import materialize, validate as validate_pins
from .run import canonical, digest
from .slot_pins import materialize as materialize_slots, validate as validate_slots
from .support_layout import _groups, _pair, _place, _readback


LIMITATIONS = [
    'Covers all exported typed moving solids and materialized rail and sleeve solids.',
    'Nominal motion enclosures use the existing one-input centered planar grammar.',
    'Loaded clearance is conditional on the support response and declared deviations of other bodies.',
    'Verified owning support pairs and declared pins with verified bore fits permit contact.',
    'Gear teeth, housings, fasteners and other unmaterialized geometry remain outside the check.',
]


def validate_config(config):
    fields = {'other_body_z_m', 'other_body_deviation_upper_m', 'deviation_source', 'min_gap_m'}
    if not isinstance(config, dict) or config.keys() - {'pin_joints', 'slot_pins'} != fields:
        raise ValueError('Expected axial coordinates, external body deviations and their source, and minimum gap')
    if not isinstance(config['deviation_source'], str) or not config['deviation_source'].strip():
        raise ValueError('Whole-assembly deviations require an explicit source')
    _num(config['min_gap_m'], True)
    z, deviations = config['other_body_z_m'], config['other_body_deviation_upper_m']
    if (not isinstance(z, dict) or not isinstance(deviations, dict) or z.keys() != deviations.keys()
            or any(not isinstance(key, str) or not key.strip() for key in z)):
        raise ValueError('Axial coordinates and deviation bounds must name the same bodies')
    for name, value in z.items():
        _num(value)
        if _num(deviations[name]) < 0:
            raise ValueError('Body deviation bounds must be nonnegative')
    if 'pin_joints' in config:
        validate_pins(config['pin_joints'])
    if 'slot_pins' in config:
        validate_slots(config['slot_pins'])


def _circle_envelope(shape, local, anchor, center, attachment_orbit):
    import cadquery as cq

    box = local.BoundingBox()
    radius = attachment_orbit + max(
        math.hypot(x/1000-anchor[0], y/1000-anchor[1])
        for x in (box.xmin, box.xmax) for y in (box.ymin, box.ymax)
    )
    world = shape.BoundingBox()
    return cq.Solid.makeCylinder(1000*radius, world.zlen, cq.Vector(1000*center[0], 1000*center[1], world.zmin))


def _nominal_envelope(winner, body, shape, local):
    import cadquery as cq

    name = body['id']
    joints = winner['mechanism']['joints']
    ground = {j['b']: j for j in joints if j['a'] == 'ground' and j['kind'] == 'revolute'}
    if name in ground:
        joint = ground[name]
        return _circle_envelope(shape, local, joint['anchor_b_m'], joint['anchor_a_m'], 0.), 'grounded_rotation'
    components = {row['id']: row for row in winner['design']['components']}
    if components[name]['kind'] == 'rod':
        upstream = [j for j in joints if j['kind'] == 'revolute' and j['b'] == name and j['a'] in ground]
        if len(upstream) == 1 and components[upstream[0]['a']]['kind'] == 'crank':
            joint = upstream[0]
            drive = ground[joint['a']]
            orbit = math.dist(joint['anchor_a_m'], drive['anchor_b_m'])
            return _circle_envelope(shape, local, joint['anchor_b_m'], drive['anchor_a_m'], orbit), 'crank_pin_and_rod_enclosure'
    outputs = [o for o in winner['outputs'] if o['body'] == name and o.get('kind') in (None, 'yoke')]
    if len(outputs) != 1:
        raise ValueError('No verified continuous nominal enclosure for body ' + name)
    output = outputs[0]
    vx, vy = output['axis_world']
    px, py = output['pivot_m']
    x0, y0, _ = body['pose']
    initial = (x0-px)*vx+(y0-py)*vy
    middle = 0. if output.get('kind') == 'yoke' else output['rod_m']
    low, high = [(middle+d-initial)*1000 for d in (-output['radius_m'], output['radius_m'])]
    box = shape.BoundingBox()
    result = (cq.Workplane('XY').box(box.xlen+(high-low)*abs(vx), box.ylen+(high-low)*abs(vy), box.zlen).val()
              .translate((box.center.x+(high+low)*vx/2, box.center.y+(high+low)*vy/2, box.center.z)))
    return result, 'centered_translation'


def _other_solids(out, winner, remaining, config):
    import cadquery as cq

    bom = {part['id']: part for part in json.loads((out / 'bom.json').read_bytes())}
    parts = []
    for body in remaining:
        name = body['id']
        path = bom[name]['step']
        source = out / path
        raw = cq.importers.importStep(str(source)).val()
        if not raw.isValid() or len(raw.Solids()) != 1:
            raise RuntimeError('Invalid packaged solid for ' + name)
        center = raw.Center()
        offset = config['other_body_z_m'][name]
        shape = raw.translate((0., 0., 1000*offset-center.z))
        local = raw.translate((-center.x, -center.y, -center.z)).rotate((0, 0, 0), (0, 0, 1),
                                                                        -math.degrees(body['pose'][2]))
        envelope, method = _nominal_envelope(winner, body, shape, local)
        metadata = {'part': name, 'body': name, 'source_step': path, 'source_step_sha256': digest(source.read_bytes()),
                    'method': method, 'z_m': offset, 'deviation_upper_m': config['other_body_deviation_upper_m'][name]}
        parts.append((metadata, shape, envelope))
    return parts


def _support_parts(out, layout, stiffness):
    import cadquery as cq

    rows = {row['body']: row for row in stiffness['supports']}
    selected_layout = layout.get('winner', layout)
    placements = {row['body']: row['origin_world_m'][2] for row in selected_layout['parts']}
    if rows.keys() != placements.keys():
        raise ValueError('Selected placement and verified support response cover different bodies')
    sources = stiffness['sources_sha256']
    parts, digests = _groups(out, stiffness['source_stages'], placements)
    if sources != digests or layout['sources_sha256'] != digests:
        raise ValueError('Support response sources differ from the layout geometry')
    allowed = set()
    placed = _place(parts, placements)
    for data, _, _ in placed:
        body, feature = data['body'], data['part']
        row = rows[body]
        if row['status'] != 'verified':
            raise ValueError('Expected verified support response')
        tol = row['model']['tolerance_m']
        if feature == body:
            solid = cq.importers.importStep(str(out / data['source_step'])).val()
            center = solid.Center()
            box = solid.BoundingBox()
            radius = max(math.dist((x, y, z), center.toTuple())
                         for x in (box.xmin, box.xmax) for y in (box.ymin, box.ymax)
                         for z in (box.zmin, box.zmax))/1000
            data['deviation_upper_m'] = (row['center_shift_upper_m'] + 2*radius*math.sin(row['tilt_upper_rad']/2)
                                         + tol['moving_m'])
        else:
            if feature not in row['fixed_parts']:
                raise ValueError('Unexpected fixed part in materialized support')
            data['deviation_upper_m'] = tol['fixed_m']+tol['fixed_mount_motion_m']
            allowed.add(frozenset((body, feature)))
        data['method'] = 'materialized_support_motion_enclosure'
    return placed, allowed


def _loaded_pair(left, right, minimum):
    pair = _pair(left, right, minimum)
    delta = left[0]['deviation_upper_m']+right[0]['deviation_upper_m']
    loaded = max(0., pair['continuous_distance_lower_bound_m']-delta)
    if pair['status'] != 'failed':
        pair['status'] = 'verified' if loaded >= minimum else 'verification_pending'
    return {**pair, 'relative_surface_deviation_upper_m': delta, 'loaded_distance_lower_bound_m': loaded}


def analyze(out, config, prerequisites, winner):
    evidence = {stage['stage']: stage['evidence'] for stage in prerequisites}
    published = {key: (out / path).read_bytes() for key, path in evidence.items()}
    layout = json.loads(published['support_layout'])
    response = json.loads(published['support_response'])
    parts, allowed = _support_parts(out, layout, response)
    included = {data['body'] for data, _, _ in parts if data['part'] == data['body']}
    remaining = [body for body in winner['mechanism']['bodies'] if body['id'] not in included]
    if {row['id'] for row in remaining} != config['other_body_z_m'].keys():
        raise ValueError('Loaded assembly clearance requires bounds and placement for every remaining body')
    parts.extend(_other_solids(out, winner, remaining, config))
    folder = out / 'assembly-clearance'
    folder.mkdir()
    pin_results, pin_contacts = [], {}
    if 'pin_joints' in config:
        pin_results, pin_contacts = materialize(out, folder, winner, parts, config['pin_joints'], _nominal_envelope)
    slot_results, slot_contacts = [], {}
    if 'slot_pins' in config:
        slot_results, slot_contacts = materialize_slots(out, folder, winner, parts, config['slot_pins'], _nominal_envelope)
    names = [data['part'] for data, _, _ in parts]
    if len(names) != len(set(names)):
        raise ValueError('Assembly part identities must be unique')
    minimum = config['min_gap_m']
    pairs = []
    for left, right in itertools.combinations(parts, 2):
        a, b = left[0], right[0]
        key = frozenset((a['part'], b['part']))
        if key in allowed:
            pairs.append({'parts': [a['part'], b['part']], 'status': 'intended_support_contact'})
            continue
        if key in pin_contacts:
            pairs.append({'parts': [a['part'], b['part']], 'status': pin_contacts[key], 'check': 'pin_bore_fit'})
            continue
        if key in slot_contacts:
            pairs.append({'parts': [a['part'], b['part']], 'status': slot_contacts[key], 'check': 'slot_pin_fit'})
            continue
        pairs.append(_loaded_pair(left, right, minimum))
    statuses = {row['status'] for row in pairs} | {bore['status'] for pin in pin_results for bore in pin['bores']}
    status = next((state for state in ('failed', 'verification_pending') if state in statuses), 'verified')
    assembly = _readback(folder, parts)
    report = {'schema_version': 1, 'status': status, 'config': config, 'parts': [data for data, _, _ in parts],
              'pairs': pairs, 'assembly_step': assembly.relative_to(out).as_posix(),
              'sources_sha256': {evidence[key]: digest(raw) for key, raw in published.items()}, 'limitations': LIMITATIONS}
    if pin_results:
        report['pin_joints'] = pin_results
        report['limitations'] = [*LIMITATIONS, 'Pin and boss geometry is evaluated after the rigid-body solve. '
                                 'Declared deviation bounds must cover the detailed joint. Pin retention, '
                                 'bearing pressure, strength and mass feedback remain open.']
    if slot_results:
        report['slot_pins'] = slot_results
    path = folder / 'result.json'
    path.write_bytes(canonical(report))
    return status, path.relative_to(out).as_posix()
