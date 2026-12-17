"""Replay the typed planar dynamics with CAD-derived joint mass properties."""
from copy import deepcopy
import json
import math

from .ir import material_record
from .linear_guide import _rail_loads
from .rotary_support import _reactions
from .run import canonical, digest


LIMITATIONS = [
    'The replay uses planar ideal joints and bolts each pin mass to the assembly envelope carrier.',
    'The planar solver uses center of mass XY and inertia about the Z axis.',
    'The existing model uses prescribed speed. Torque and force comparisons are sampled.',
    'Clearance under load remains conditional on the declared continuous force and deviation bounds.',
]


def validate_config(config):
    if not isinstance(config, dict) or config.keys() != {'pin_material'}:
        raise ValueError('Declare the homogeneous pin material for detailed dynamics')
    material_record(config['pin_material'])


def _properties(solid, density):
    center = solid.Center().toTuple()
    return {'mass_kg': density*solid.Volume()*1e-9, 'center_world_m': [coordinate/1000 for coordinate in center],
            'inertia_kg_m2': density*solid.matrixOfInertia(solid)[2][2]*1e-15}


def _combine(items):
    mass = sum(item['mass_kg'] for item in items)
    center = [sum(item['mass_kg']*item['center_world_m'][axis] for item in items)/mass for axis in range(3)]
    inertia = sum(item['inertia_kg_m2']+item['mass_kg']*math.dist(center[:2], item['center_world_m'][:2])**2
                  for item in items)
    return mass, center, inertia


def _local_shift(dx, dy, angle):
    c, s = math.cos(angle), math.sin(angle)
    return c*dx+s*dy, -s*dx+c*dy


def reframe(winner, components):
    """Move body frames to the new COM without moving any joint in space."""
    updated = deepcopy(winner)
    graph = updated['mechanism']
    shifts, changes = {}, {}
    for body in graph['bodies']:
        name = body['id']
        if name not in components:
            continue
        mass, center, inertia = _combine(components[name])
        x, y, angle = body['pose']
        delta = center[0]-x, center[1]-y
        shifts[name] = delta
        changes[name] = {'original_mass_kg': body['mass_kg'], 'original_inertia_kg_m2': body['inertia_kg_m2'],
                         'mass_kg': mass, 'inertia_kg_m2': inertia, 'center_world_m': center,
                         'com_shift_world_xy_m': delta, 'components': components[name]}
        body.update(pose=[*center[:2], angle], mass_kg=mass, inertia_kg_m2=inertia)
    local = {body['id']: _local_shift(*shifts[body['id']], body['pose'][2])
             for body in graph['bodies'] if body['id'] in shifts}
    for joint in graph['joints']:
        for side in ('a', 'b'):
            field = f'anchor_{side}_m'
            if field in joint and joint[side] in local:
                joint[field] = [p-d for p, d in zip(joint[field], local[joint[side]])]
    fixed_angles = {joint['b'] for joint in graph['joints']
                    if joint['kind'] == 'prismatic' and joint['a'] == 'ground'}
    for load in updated['case']['loads']:
        dx, dy = shifts.get(load['body'], (0., 0.))
        fx, fy, torque = load['wrench_com']
        if (fx or fy) and math.hypot(dx, dy) > 1e-12 and load['body'] not in fixed_angles:
            raise ValueError('A shifted rotating body with an external force needs a body-fixed load point')
        load['wrench_com'] = [fx, fy, torque-dx*fy+dy*fx]
    return updated, changes


def _measure_components(out, assembly, pin_material):
    import cadquery as cq

    bom = {row['id']: row for row in json.loads((out/'bom.json').read_bytes())}
    details = {row['part']: row for row in assembly['parts']}
    components = {}
    for pin in [*assembly.get('pin_joints', []), *assembly.get('slot_pins', [])]:
        hardware = details[pin['pin']]
        carrier = hardware['body']
        components.setdefault(carrier, [details[carrier]]).append(hardware)
        for bore in pin.get('bores', []):
            components.setdefault(bore['body'], [details[bore['body']]])
    assembled = {}
    for name, parts in components.items():
        measured = []
        for part in parts:
            path = part.get('detailed_step', part['source_step'])
            sha = part.get('detailed_step_sha256', part['source_step_sha256'])
            source = out/path
            if digest(source.read_bytes()) != sha:
                raise ValueError('Detailed dynamics STEP does not match the assembly manifest')
            solid = cq.importers.importStep(str(source)).val()
            if not solid.isValid() or len(solid.Solids()) != 1:
                raise RuntimeError('Detailed dynamics requires valid re-imported solids')
            density = bom[name]['density_kg_m3'] if part['part'] == name else pin_material['density_kg_m3']
            measured.append({'part': part['part'], 'step': path, 'sha256': sha, 'density_kg_m3': density,
                             **_properties(solid, density)})
        assembled[name] = measured
    return assembled


def _support_caps(out, spec, support_source, cases):
    prior = json.loads((out/support_source).read_bytes())
    declarations = {row['body']: row['model'] for row in prior['supports']}
    results = []
    for stage in prior['source_stages']:
        path = stage['evidence']
        raw = (out/path).read_bytes()
        if digest(raw) != prior['sources_sha256'][path]:
            raise ValueError('Support geometry does not match the verified response sources')
        local = json.loads(raw)
        linear = stage['stage'] == 'linear_guides'
        for support in local['guides' if linear else 'supports']:
            name, joint = support['body'], support['joint']
            limits = spec['load_balance']
            if linear:
                frame = support['frame']
                loads = _rail_loads(cases, joint, name, frame['origin_world_m'][:2], frame['axis_world'][:2],
                                    support['travel_guide_m'], support['inside_planes_guide_m'],
                                    support['configuration']['reaction_span_m'], limits)
                forces = [[abs(item['normal_force_on_rail_n']) for item in row['rail_actions']]
                          for case in loads for row in case['samples']]
            else:
                loads = _reactions(cases, name, joint, support['sleeve_centers_z_m'], limits)
                forces = [[math.hypot(*vector) for vector in row['forces_on_sleeves_n']]
                          for case in loads for row in case['samples']]
            peak = [max(row[index] for row in forces) for index in range(2)]
            cap = declarations[name]['force_upper_n']
            results.append({'body': name, 'peak_n': peak, 'declared_cap_n': cap,
                            'passed': all(actual <= limit for actual, limit in zip(peak, cap))})
    return results


def analyze(out, spec, prerequisites, *, winner):
    from .machine import _chrono, _load_transfer

    clearance_source, support_source = (stage['evidence'] for stage in prerequisites)
    path = out/clearance_source
    assembly_bytes = path.read_bytes()
    assembly = json.loads(assembly_bytes)
    model = spec['detailed_dynamics']
    replay, changes = reframe(winner, _measure_components(out, assembly, model['pin_material']))
    folder = out/'detailed-dynamics'
    folder.mkdir()
    result = {'schema_version': 1, 'assembly_sha256': digest(assembly_bytes),
              'pin_material': model['pin_material'], 'mass_changes': changes, 'limitations': LIMITATIONS}
    graph = {'mechanism': replay['mechanism'], 'case': replay['case']}
    (folder/'mechanism.json').write_bytes(canonical(graph))
    result['mechanism'] = 'detailed-dynamics/mechanism.json'
    comparison = _chrono(spec['chrono'], replay['samples'], replay, replay['case'], 1, out, folder.name)
    result['comparison'] = comparison
    status = comparison['status']
    if status == 'verified':
        transfer = _load_transfer(out, replay, [comparison], spec['load_balance'],
                                  path='detailed-dynamics/load-transfer.json')
        result['load_transfer'] = transfer
        status = transfer['status']
        if status == 'verified':
            dynamics = json.loads((out/comparison['evidence']).read_bytes())
            peak = dynamics['reference']['summary']['peak_abs_driver_torque_nm']
            maximum = spec['design']['requirement']['peak_torque_nm_max']
            caps = _support_caps(out, spec, support_source, json.loads((out/transfer['evidence']).read_bytes())['cases'])
            result.update(peak_abs_driver_torque_nm=peak, torque_limit_nm=maximum, support_force_checks=caps)
            if peak > maximum or any(not row['passed'] for row in caps):
                status = 'failed'
    result['status'] = status
    path = folder/'result.json'
    path.write_bytes(canonical(result))
    return status, path.relative_to(out).as_posix()
