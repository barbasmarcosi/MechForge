"""Preliminary single-shear pin demands using the verified detailed load replay."""
import json
import math

from .ir import _num
from .run import canonical, digest


_STRESSES = {'shear_pa', 'bending_pa', 'bearing_a_pa', 'bearing_b_pa'}
LIMITATIONS = [
    'Nominal single-shear circular pin and average projected bore pressure.',
    'Bending uses a declared cantilever load model with the full plate span as the lever bound.',
    'Allowables, whole-travel force envelope and axial positioning allowance are case inputs.',
    'Contact stress, stress concentrations, retention capacity and fatigue remain open.',
]


def validate_config(config):
    fields = {'a', 'b', 'force_upper_n', 'force_source', 'allowable_source', 'allowables_pa',
              'axial_uncertainty_m'}
    if not isinstance(config, list) or not config:
        raise ValueError('Declare at least one pin strength check')
    identifiers = set()
    for row in config:
        if not isinstance(row, dict) or row.keys() != fields:
            raise ValueError('Expected directed joint, force envelope, axial allowance and sourced allowables')
        if any(not isinstance(row[key], str) or not row[key].strip() for key in
               ('a', 'b', 'force_source', 'allowable_source')):
            raise ValueError('Pin strength requires identifiers and sources')
        key = row['a'], row['b']
        if key in identifiers or key[0] == key[1]:
            raise ValueError('Declare each directed joint only once')
        identifiers.add(key)
        _num(row['force_upper_n'], True)
        if _num(row['axial_uncertainty_m']) < 0:
            raise ValueError('Axial uncertainty must be nonnegative')
        allowables = row['allowables_pa']
        if not isinstance(allowables, dict) or allowables.keys() != _STRESSES:
            raise ValueError('Declare positive limits for shear, bending and both bore pressures')
        for value in allowables.values():
            _num(value, True)


def demands(force, radius, lever, engagement):
    area = math.pi*radius**2
    modulus = math.pi*radius**3/4
    return {'shear_pa': force/area, 'bending_pa': force*lever/modulus,
            'bearing_a_pa': force/(2*radius*engagement[0]), 'bearing_b_pa': force/(2*radius*engagement[1])}


def _axial_range(out, path, sha):
    import cadquery as cq

    source = out/path
    if digest(source.read_bytes()) != sha:
        raise ValueError('Pin strength STEP differs from the verified source')
    shape = cq.importers.importStep(str(source)).val()
    bounds = shape.BoundingBox()
    return bounds.zmin/1000, bounds.zmax/1000


def _joint_force(cases, index, names, tolerance):
    peak = None
    label = f'joint:{index}'
    for case in cases:
        for sample in case['samples']:
            actions = [next((a for a in sample['bodies'][name]['actions'] if a['source'] == label), None)
                       for name in names]
            if any(action is None for action in actions):
                raise ValueError('Missing joint action in the detailed load transfer')
            a, b = actions[0]['force_n'], actions[1]['force_n']
            if math.hypot(*(left+right for left, right in zip(a, b))) > tolerance:
                raise ValueError('Transferred pin forces are not in equilibrium')
            force = max(math.hypot(*a), math.hypot(*b))
            if peak is None or force > peak['force_n']:
                peak = {'force_n': force, 'input_angle_rad': sample['input_angle_rad'], 'source': case['source']}
    if peak is None:
        raise ValueError('Detailed load transfer has no pin samples')
    return peak


def _one(out, profile, joint, pin, model, cases, tolerance):
    names = tuple(bore['body'] for bore in joint['bores'])
    peak = _joint_force(cases, joint['joint'], names, tolerance)
    ends = _axial_range(out, pin['source_step'], pin['source_step_sha256'])
    plates = [_axial_range(out, bore['detailed_step'], bore['detailed_step_sha256']) for bore in joint['bores']]
    ambiguity = model['axial_uncertainty_m']
    engagement = [min(ends[1], high)-max(ends[0], low)-2*ambiguity for low, high in plates]
    radius = joint['radius_m']-profile['pin_tolerance_m']
    if radius <= 0 or any(length <= 0 for length in engagement):
        raise ValueError('Pin tolerance envelope leaves no guaranteed section or engagement')
    lever = max(high for _, high in plates)-min(low for low, _ in plates)+2*ambiguity
    force = model['force_upper_n']
    sampled = demands(peak['force_n'], radius, lever, engagement)
    upper = demands(force, radius, lever, engagement)
    limits = model['allowables_pa']
    exceeded = [key for key, demand in sampled.items() if demand > limits[key]]
    unresolved = [key for key, demand in upper.items() if demand > limits[key]]
    contradicted = peak['force_n'] > force
    status = 'failed' if contradicted or exceeded else 'verification_pending' if unresolved else 'verified'
    return {'joint': joint['joint'], 'pin': pin['part'], 'status': status, 'model': model,
            'peak_sample': peak, 'radius_lower_m': radius, 'engagement_lower_m': engagement,
            'lever_upper_m': lever, 'peak_sample_demand_pa': sampled, 'envelope_demand_pa': upper,
            'contradicted_force_cap': contradicted, 'sample_demand_exceeded': exceeded,
            'envelope_limits_unresolved': unresolved}


def analyze(out, spec, prerequisites):
    paths = {s['stage']: s['evidence'] for s in prerequisites}
    payloads = {name: (out/path).read_bytes() for name, path in paths.items()}
    assembly, detailed = (json.loads(payloads[name]) for name in ('assembly_clearance', 'detailed_dynamics'))
    if digest(payloads['assembly_clearance']) != detailed['assembly_sha256']:
        raise ValueError('Pin strength requires the assembly used by detailed dynamics')
    transfer_path = detailed['load_transfer']['evidence']
    transfer_bytes = (out/transfer_path).read_bytes()
    cases = json.loads(transfer_bytes)['cases']
    profiles = spec['assembly_clearance']['pin_joints']
    models = {(row['a'], row['b']): row for row in spec['pin_strength']}
    pins = {part['part']: part for part in assembly['parts']}
    required = {(p['a'], p['b']) for p in profiles}
    if models.keys() != required or len(profiles) != len(assembly['pin_joints']):
        raise ValueError('Strength declarations must cover exactly the materialized pins')
    rows = []
    for profile, joint in zip(profiles, assembly['pin_joints']):
        key = profile['a'], profile['b']
        if tuple(bore['body'] for bore in joint['bores']) != key:
            raise ValueError('Pin strength profiles differ from assembled joints')
        rows.append(_one(out, profile, joint, pins[joint['pin']], models[key], cases,
                         spec['load_balance']['force_n']))
    states = {row['status'] for row in rows}
    status = next((state for state in ('failed', 'verification_pending') if state in states), 'verified')
    folder = out/'pin-strength'
    folder.mkdir()
    path = folder/'result.json'
    path.write_bytes(canonical({'schema_version': 1, 'status': status, 'joints': rows,
                                'sources_sha256': {**{paths[name]: digest(raw) for name, raw in payloads.items()},
                                                   transfer_path: digest(transfer_bytes)}, 'limitations': LIMITATIONS}))
    return status, path.relative_to(out).as_posix()
