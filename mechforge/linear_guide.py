"""Materialize paired rails for typed, centered planar prismatic outputs."""
import json
import math

from .compiler import _check_solid, part
from .ir import _num, material_record
from .run import canonical, digest


LIMITATIONS = [
    'Local subassembly with straight rails and a centered rigid slider or yoke.',
    'Clearance is continuous for nominal axis-only motion of this subassembly.',
    'Mapped normal force and in-plane moment are ideal static-equivalent resultants at two stations.',
    'Contact, compliance, friction, wear, loaded clearance, mounts and collisions with other bodies remain open.',
]
_LENGTHS = {'side_gap_m', 'min_gap_m', 'rail_width_m', 'rail_height_m', 'end_margin_m', 'reaction_span_m'}
_READBACK_ALLOWANCE_M = 1e-8


def validate_config(config):
    if not isinstance(config, list) or not config:
        raise ValueError('Declare a nonempty list of linear guides')
    bodies = set()
    for row in config:
        if not isinstance(row, dict) or row.keys() != _LENGTHS | {'body', 'material'}:
            raise ValueError('Expected a body, rail dimensions, nominal/minimum gap, reaction span and material')
        if type(row['body']) is not str or not row['body'].strip() or row['body'] in bodies:
            raise ValueError('Declare a distinct typed output body for each linear guide')
        bodies.add(row['body'])
        for key in _LENGTHS:
            _num(row[key], positive=True)
        material_record(row['material'])


def _select(winner, name):
    graph = winner['mechanism']
    outputs = [row for row in winner['outputs'] if row['body'] == name]
    if len(outputs) != 1 or outputs[0].get('kind') not in (None, 'yoke'):
        raise ValueError('Linear guide requires a centered slider or yoke output: ' + name)
    output = outputs[0]
    joints = [(i, j) for i, j in enumerate(graph['joints'])
              if j['kind'] == 'prismatic' and j['a'] == 'ground' and j['b'] == name]
    if len(joints) != 1:
        raise ValueError('Expected one ground-mounted prismatic joint')
    index, joint = joints[0]
    body = next(row for row in graph['bodies'] if row['id'] == name)
    axis = joint['axis_a']
    phi = math.atan2(axis[1], axis[0])
    origin = joint['anchor_a_m']
    if (joint['anchor_b_m'] != [0., 0.] or output['pivot_m'] != origin or output['axis_world'] != axis
            or abs(math.remainder(body['pose'][2]-phi, math.tau)) > 1e-12):
        raise ValueError('The guide requires matching body, output and joint frames')
    radius = output['radius_m']
    middle = 0. if output.get('kind') == 'yoke' else output['rod_m']
    return body, index, origin, axis, phi, (middle-radius, middle+radius)


def _project(point, origin, axis):
    x, y = (p-o for p, o in zip(point, origin))
    u, v = axis
    return x*u+y*v, -x*v+y*u


def _readback(shape, properties, filename):
    import cadquery as cq

    cq.exporters.export(shape, str(filename))
    loaded = cq.importers.importStep(str(filename)).val()
    if not loaded.isValid() or len(loaded.Solids()) != 1:
        raise RuntimeError('Guide part failed STEP readback')
    _check_solid(loaded, shape, properties, filename.name)
    return loaded


def _rail_loads(cases, joint_index, name, origin, axis, travel, inside, span, limits):
    """Resolve each ideal action into a pair of signed unilateral normal forces."""
    result = []
    for case in cases:
        peaks = [0., 0.]
        samples = []
        for sample in case['samples']:
            row = sample['bodies'][name]
            action, = [a for a in row['actions'] if a['source'] == f'joint:{joint_index}']
            x, y = _project(action['point_m'], origin, axis)
            along, normal = _project(action['force_n'], (0., 0.), axis)
            couple = action['couple_nm']
            if (abs(y) > _READBACK_ALLOWANCE_M or not travel[0]-_READBACK_ALLOWANCE_M <= x <= travel[1]+_READBACK_ALLOWANCE_M
                    or abs(along) > limits['force_n']):
                raise ValueError('Transferred action is outside the declared centered guide model')
            equivalents = [normal/2-couple/span, normal/2+couple/span]
            contacts = []
            for offset, force in zip((-span/2, span/2), equivalents):
                rail = 0 if force >= 0 else 1
                contacts.append({'rail': rail, 'position_guide_m': [x+offset, inside[rail], 0.],
                                 'normal_force_on_rail_n': -force})
                peaks[rail] = max(peaks[rail], abs(force))
            if (abs(sum(equivalents)-normal) > limits['force_n']
                    or abs((equivalents[1]-equivalents[0])*span/2-couple) > limits['moment_nm']):
                raise RuntimeError('Rail load decomposition did not recover the ideal joint wrench')
            samples.append({'input_angle_rad': sample['input_angle_rad'], 'center_station_m': x,
                            'ideal_normal_force_on_body_n': normal, 'ideal_couple_on_body_nm': couple,
                            'rail_actions': contacts})
        result.append({'source': case['source'], 'peak_normal_load_by_rail_n': peaks, 'samples': samples})
    return result


def _one(config, out, folder, winner, cases, bom, limits):
    import cadquery as cq

    name = config['body']
    body, joint_index, origin, axis, angle, travel = _select(winner, name)
    row = bom[name]
    source = out / row['step']
    shape = cq.importers.importStep(str(source)).val()
    center = shape.Center()
    initial, _ = _project(body['pose'][:2], origin, axis)
    local = (shape.translate((-center.x, -center.y, -center.z))
             .rotate((0, 0, 0), (0, 0, 1), -math.degrees(angle)))
    box = local.BoundingBox()
    length, width, height = (v/1000 for v in (box.xlen, box.ylen, box.zlen))
    trial = {'configuration': config, 'body': name, 'joint': joint_index,
             'moving_step': row['step'], 'moving_step_sha256': digest(source.read_bytes()),
             'frame': {'origin_world_m': [*origin, 0.], 'axis_world': [*axis, 0.],
                       'normal_world': [-axis[1], axis[0], 0.]},
             'travel_guide_m': travel, 'moving_bounds_m': [length, width, height]}
    if config['reaction_span_m'] >= length-_READBACK_ALLOWANCE_M or config['rail_height_m'] < height-_READBACK_ALLOWANCE_M:
        return {**trial, 'status': 'failed', 'failures': ['contact_stations_or_rail_height']}
    folder.mkdir()
    rail_length = travel[1]-travel[0]+length+2*config['end_margin_m']
    rail_props, stock = part('slider', 0., rail_length, config['rail_width_m'], config['rail_height_m'],
                             0., config['material']['density_kg_m3'])
    rail_x = (travel[0]+travel[1])/2
    rail_y = width/2+config['side_gap_m']+config['rail_width_m']/2
    rails = []
    parts = []
    for i, side in enumerate((-1, 1)):
        path = folder / f'rail-{i+1}.step'
        rail = _readback(stock.translate((1000*rail_x, 1000*side*rail_y, 0.)), rail_props, path)
        rails.append(rail)
        parts.append({'id': f'{name}:rail:{i+1}', 'ground_joint': joint_index,
                      'material': config['material'], **rail_props, 'step': path.relative_to(out).as_posix()})
    block = _readback(local.translate((1000*initial, 0., 0.)), row, folder / 'moving.step')
    path = folder / 'assembly.step'
    cq.exporters.export(cq.Compound.makeCompound([*rails, block]), str(path))
    assembly = cq.importers.importStep(str(path)).val()
    solids = sorted(assembly.Solids(), key=lambda solid: solid.Center().y)
    if not assembly.isValid() or len(solids) != 3:
        raise RuntimeError('Guide assembly failed STEP readback')
    rails = [solids[0], solids[2]]
    block = solids[1]
    _check_solid(block, local.translate((1000*initial, 0., 0.)), row, name)
    for rail, side in zip(rails, (-1, 1)):
        _check_solid(rail, stock.translate((1000*rail_x, 1000*side*rail_y, 0.)), rail_props, name)
    inside = [rails[0].BoundingBox().ymax/1000, rails[1].BoundingBox().ymin/1000]
    end_margin = min(min((1000*(travel[0]-initial)+block.BoundingBox().xmin)-rail.BoundingBox().xmin,
                         rail.BoundingBox().xmax-(1000*(travel[1]-initial)+block.BoundingBox().xmax))
                     for rail in rails)/1000
    lateral = [block.BoundingBox().ymin/1000-inside[0], inside[1]-block.BoundingBox().ymax/1000]
    pose_gaps = [[block.translate((1000*(x-initial), 0., 0.)).distance(rail)/1000 for rail in rails]
                 for x in (travel[0], initial, travel[1])]
    lower = min(lateral)-_READBACK_ALLOWANCE_M
    if not all(abs(gap-bound) <= _READBACK_ALLOWANCE_M for gaps in pose_gaps for gap, bound in zip(gaps, lateral)):
        raise RuntimeError('CAD distances disagree with the axis-only separating planes')
    loads = _rail_loads(cases, joint_index, name, origin, axis, travel, inside, config['reaction_span_m'], limits)
    failures = [gate for gate, passed in (('nominal_gap', lower >= config['min_gap_m']),
                                          ('end_margin', end_margin >= config['end_margin_m']-_READBACK_ALLOWANCE_M))
                if not passed]
    return {**trial, 'status': 'failed' if failures else 'verified', 'failures': failures,
            'assembly_step': path.relative_to(out).as_posix(),
            'moving_local_step': (folder / 'moving.step').relative_to(out).as_posix(),
            'initial_station_m': initial, 'nominal_gap_lower_bound_m': lower,
            'readback_allowance_m': _READBACK_ALLOWANCE_M, 'cad_gaps_at_travel_limits_and_initial_m': pose_gaps,
            'end_margin_m': end_margin, 'inside_planes_guide_m': inside, 'rail_parts': parts, 'loads': loads}


def analyze(out, winner, config, load_path, limits):
    cases = json.loads((out / load_path).read_bytes())['cases']
    if not cases or any(case['status'] != 'verified' for case in cases):
        raise ValueError('Expected verified load cases for linear guides')
    bom = {row['id']: row for row in json.loads((out / 'bom.json').read_bytes())}
    root = out / 'linear-guides'
    root.mkdir()
    guides = [_one(item, out, root / f'guide-{i:02d}', winner, cases, bom, limits)
              for i, item in enumerate(config, start=1)]
    report = {'schema_version': 1, 'status': 'verified' if all(g['status'] == 'verified' for g in guides) else 'failed',
              'load_transfer': load_path, 'load_transfer_sha256': digest((out / load_path).read_bytes()),
              'guides': guides, 'limitations': LIMITATIONS}
    path = root / 'result.json'
    path.write_bytes(canonical(report))
    return report['status'], path.relative_to(out).as_posix()
