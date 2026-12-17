"""E071: local solid FEM for a pin-ended rectangular link in a verified typed machine."""
import json
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from .backends import run_worker
from .planar import rot
from .run import canonical, digest

ROOT = Path(__file__).resolve().parents[1]
LIMITATIONS = [
    'One homogeneous rectangular rod with two centered ideal pin reactions and zero external COM wrench.',
    'The end reactions are face tractions and the rigid-body inertia is distributed over the volume.',
    'A 3-2-1 gauge suppresses rigid motion. The verified quantity is nominal midsection axial stress '
    'at the selected sample. Physical pin contact, holes, local peak stress, buckling and fatigue remain open.',
]


def _input(spec):
    path = (ROOT / spec['machine_archive']).resolve()
    if ROOT not in path.parents or path.suffix != '.zip':
        raise ValueError('Expected a machine evidence ZIP inside the repository')
    if digest(path.read_bytes()) != spec['archive_sha256']:
        raise ValueError('Source archive SHA-256 mismatch')
    validate_config({k: v for k, v in spec.items() if k not in ('machine_archive', 'archive_sha256')})
    return path


def validate_config(spec):
    keys = {'body', 'case_index', 'material', 'mesh_divisions', 'limits', 'timeout_s'}
    if not isinstance(spec, dict) or spec.keys() != keys:
        raise ValueError('Expected ' + ', '.join(sorted(keys)))
    if not isinstance(spec['body'], str) or not spec['body']:
        raise ValueError('Expected a rod body ID')
    material, limits, divisions = spec['material'], spec['limits'], spec['mesh_divisions']
    if (not isinstance(material, dict)
            or material.keys() != {'label', 'source', 'young_pa', 'poisson', 'density_kg_m3'}
            or not all(isinstance(material[k], str) and material[k].strip() for k in ('label', 'source'))
            or not all(_positive(material[k]) for k in ('young_pa', 'density_kg_m3', 'poisson'))
            or material['poisson'] >= .5):
        raise ValueError('Declare a sourced isotropic elastic material')
    if (not isinstance(limits, dict)
            or limits.keys() != {'stress_error_rel', 'stress_refinement_rel', 'force_n', 'moment_nm', 'gauge_n'}
            or not all(_positive(v) for v in limits.values())):
        raise ValueError('Declare stress, equilibrium and gauge tolerances')
    if (not isinstance(divisions, list) or len(divisions) != 2
            or any(type(d) is not int or not 2 <= d <= 6 for d in divisions) or divisions[0] >= divisions[1]):
        raise ValueError('Declare two increasing thickness divisions in 2..6')
    if not _positive(spec['timeout_s']) or spec['timeout_s'] > 1200:
        raise ValueError('timeout_s is outside 0..1200')
    index = spec['case_index']
    if type(index) is not int or index < 0:
        raise ValueError('Invalid case index')


def _positive(v):
    return type(v) in (int, float) and math.isfinite(v) and v > 0


def _source(archive, spec):
    manifest = json.loads(archive.read('manifest.json'))
    hashes = manifest['artifacts_sha256']
    names = archive.namelist()
    if (manifest['task'] != 'requirements_to_machine' or manifest['status'] != 'verified'
            or len(names) != len(hashes) + 1 or set(names) != hashes.keys() | {'manifest.json'}):
        raise ValueError('Expected the intact archive of a verified machine run')
    for name, hashed in hashes.items():
        if digest(archive.read(name)) != hashed:
            raise ValueError('Source artifact hash mismatch: ' + name)
    machine = json.loads(archive.read('result.json'))
    request = json.loads(archive.read('request.json'))['spec']
    if 'selected_bundle' in machine:
        prefix = machine['selected_bundle']
        local = json.loads(archive.read(f'{prefix}/result.json'))
        return _select(lambda path: archive.read(f'{prefix}/{path}'), local, request, spec)
    return _select(archive.read, machine, request, spec)


def _select(read, machine, request, spec):
    load_bytes = read('load-transfer.json')
    loads = json.loads(load_bytes)['cases']
    if request['family'] != 'typed_planar' or spec['case_index'] >= len(loads):
        raise ValueError('Expected a typed planar load case')
    loads = loads[spec['case_index']]
    winner = machine['winner']
    name = spec['body']
    component = next((c for c in winner['design']['components'] if c['id'] == name), None)
    if component is None or component['kind'] != 'rod' or loads['status'] != 'verified':
        raise ValueError('Expected a verified rectangular rod')
    graph = winner['mechanism']
    body = next(b for b in graph['bodies'] if b['id'] == name)
    default = request['design']['material']
    record = body.get('material')
    density = default['density_kg_m3'] if record is None else record['density_kg_m3']
    if not math.isclose(density, spec['material']['density_kg_m3'], rel_tol=1e-8):
        raise ValueError('Material density must match the verified dynamic model')
    if record is not None and (record != component.get('material') or record['id'] != spec['material']['label']):
        raise ValueError('Structural material identity must match the verified dynamic model')
    dims = component['params']['length_m'], default['link_width_m'], default['link_thickness_m']
    members = [i for i, j in enumerate(graph['joints']) if name in (j['a'], j['b'])]
    if len(members) != 2 or any(graph['joints'][i]['kind'] != 'revolute' for i in members):
        raise ValueError('Rod must connect through exactly two ideal pins')
    reference_bytes = read(loads['source'])
    reference = json.loads(reference_bytes)['reference']
    index = 3 * reference['body_order'].index(name)
    if len(loads['samples']) != len(reference['rows']):
        raise ValueError('Load snapshots do not cover the full reference cycle')
    snapshots = []
    for i, (sample, row) in enumerate(zip(loads['samples'], reference['rows'])):
        if sample['input_angle_rad'] != row['theta_rad']:
            raise ValueError('Load angle differs from the reference dynamics')
        evaluated = _snapshot(sample['bodies'][name], row, index, body['mass_kg'],
                              graph['gravity_m_s2'], dims, members)
        snapshots.append({**evaluated, 'sample_index': i, 'input_angle_rad': row['theta_rad']})
    snapshot = max(snapshots, key=lambda record: max(map(abs, record['nominal_edge_stress_pa'])))
    bom = next(part for part in json.loads(read('bom.json')) if part['id'] == name)
    if record != bom.get('material'):
        raise ValueError('Structural material identity differs from the verified BOM')
    step = machine['package']['mass_properties'][name]
    step_bytes = read(bom['step'])
    return {'dimensions_m': dims, 'selected': snapshot, 'samples_screened': len(snapshots),
            **({'dynamic_material': record} if record is not None else {}),
            'step_path': bom['step'], 'step_sha256': digest(step_bytes),
            'load_transfer_sha256': digest(load_bytes), 'dynamics_reference_sha256': digest(reference_bytes),
            'center_mm': step['center_mm'], 'angle_rad': body['pose'][2]}, step_bytes


def _snapshot(record, row, offset, mass, gravity, dims, members):
    length, width, thickness = dims
    pose = record['pose_planar_si']
    if pose != row['q'][offset:offset+3]:
        raise ValueError('Body frame differs from the reference dynamics')
    local = rot(-pose[2])
    motions = row['a'][offset:offset+3]
    rho = mass / math.prod(dims)
    origin_xy = rho * (local @ (np.asarray(gravity) - motions[:2]))
    omega2 = row['v'][offset+2] ** 2
    alpha = motions[2]
    gradient = rho * np.array([[omega2, alpha, 0.], [-alpha, omega2, 0.], [0., 0., 0.]])
    origin = [*origin_xy, 0.]
    end_forces = {}
    joint_tags = {f'joint:{j}' for j in members}
    tags = [action['source'] for action in record['actions']]
    if len(set(tags)) != len(tags) or set(tags) != joint_tags | {'gravity', 'external_com', 'inertia'}:
        raise ValueError('Unexpected action in the archived load system')
    for action in record['actions']:
        tag = action['source']
        if tag == 'external_com' and (any(action['force_n']) or action['couple_nm']):
            raise ValueError('External rod wrenches require a separate load introduction model')
        if tag in joint_tags:
            xy = local @ (np.asarray(action['point_m']) - pose[:2])
            side = -1 if xy[0] < 0 else 1
            if side in end_forces or math.dist(xy, [side*length/2, 0.]) > 1e-8 or action['couple_nm']:
                raise ValueError('Expected two centered end forces without joint couples')
            end_forces[side] = [*(local @ action['force_n']), 0.]
    left, right = end_forces[-1], end_forces[1]
    section = _section_reference(dims, origin, gradient, left)
    return {'end_forces_n': [left, right], 'body_force_density': {'origin_n_m3': origin,
            'gradient_n_m4': gradient.tolist()}, **section}


def _section_reference(dims, origin, gradient, left_force):
    """Cut the rod at x=0 and integrate the loads on its left half."""
    length, width, thickness = dims
    half, area = length/2, width*thickness
    inertia = thickness * width**3 / 12
    axial = -(left_force[0] + area * (origin[0]*half - gradient[0][0]*half**2/2))
    moment = (half*left_force[1] + area*(origin[1]*half**2/2 - gradient[1][0]*half**3/3)
              + gradient[0][1]*inertia*half)
    center = axial / area
    edge = moment * width / (2 * inertia)
    return {'midsection_axial_force_n': float(axial), 'midsection_bending_moment_nm': float(moment),
            'nominal_edge_stress_pa': [float(center + edge), float(center - edge)]}


def _localize(raw, source, out):
    import cadquery as cq

    incoming = out / 'source.step'
    incoming.write_bytes(raw)
    original = cq.importers.importStep(str(incoming)).val()
    local = original.translate(tuple(-v for v in source['center_mm'])).rotate(
        (0, 0, 0), (0, 0, 1), -math.degrees(source['angle_rad']))
    bounds = local.BoundingBox()
    if (not local.isValid() or len(local.Solids()) != 1
            or math.dist(local.Center().toTuple(), (0., 0., 0.)) > 1e-5
            or math.dist((bounds.xlen, bounds.ylen, bounds.zlen), [1000*d for d in source['dimensions_m']]) > 1e-5
            or not math.isclose(local.Volume(), math.prod(source['dimensions_m'])*1e9, rel_tol=1e-7)):
        raise ValueError('Archived STEP does not match the rectangular dynamic link')
    path = out / 'rod_local.step'
    cq.exporters.export(local, str(path))
    return path, cq.__version__


def _job(source, step, material, work_dir, divisions):
    length, width, thickness = source['dimensions_m']
    x, y, z = length/2, width/2, thickness/2
    points = [([-x, -y, -z], [1, 2, 3]), ([x, -y, -z], [2, 3]), ([-x, y, -z], [3])]
    return {'step_file': str(step.resolve()), 'step_scale_to_m': .001, 'mesh_size_m': thickness/divisions,
            'work_dir': str(work_dir.resolve()), 'material': material, 'split_x_m': [0.],
            'bands': [{'id': 'midsection', 'x_m': 0., 'half_width_m': 1e-7}],
            'constraints': [{'region': {'point_m': point, 'max_distance_m': 1e-7}, 'dofs': dofs}
                            for point, dofs in points],
            'tractions': [{'region': {'plane': 'x', 'value_m': v}, 'kind': 'uniform_force', 'force_n': f}
                          for v, f in zip((-x, x), source['selected']['end_forces_n'])],
            'body_force_density': source['selected']['body_force_density']}


def _measure(result, width):
    nodes = result['bands'][0]['nodes']
    coordinates = np.asarray([n['x'][1:] for n in nodes])
    stresses = np.asarray([n['s'][0] for n in nodes])
    system = np.column_stack((np.ones(len(nodes)), coordinates))
    fit, _, rank, _ = np.linalg.lstsq(system, stresses, rcond=None)
    if rank != 3 or not np.isfinite(fit).all():
        raise ValueError('Midsection stress data do not span the section')
    return {'edge_stress_pa': [float(fit[0] - fit[1]*width/2), float(fit[0] + fit[1]*width/2)],
            'fit_rms_pa': float(np.sqrt(np.mean((system @ fit - stresses)**2))), 'node_count': len(nodes)}


def search(spec, out):
    path = _input(spec)
    with ZipFile(path) as archive:
        source, step_bytes = _source(archive, spec)
    return _solve(spec, out, source, step_bytes)


def analyze_machine(spec, folder, request, machine):
    """Analyze a link from the current machine package before it is published."""
    source, step_bytes = _select(lambda name: (folder / name).read_bytes(), machine, request, spec)
    out = folder / 'link-fem'
    out.mkdir()
    (out / 'request.json').write_bytes(canonical(spec))
    return _solve(spec, out, source, step_bytes)


def _solve(spec, out, source, step_bytes):
    (out / 'selected_load.json').write_bytes(canonical(source))
    levels, checks = [], []
    result = {'schema_version': 1, 'material': spec['material'], 'selected_load': source,
              'levels': levels, 'checks': checks, 'limitations': LIMITATIONS, 'backend': {}}

    def finish(status):
        result['summary'] = {'status': status, 'failed_checks': [c['id'] for c in checks if not c['passed']]}
        return result

    def gate(name, value, key):
        limit = spec['limits'][key]
        checks.append({'id': name, 'value': value, 'limit': limit, 'passed': value <= limit})

    try:
        step, version = _localize(step_bytes, source, out)
    except ImportError:
        return finish('backend_cad_unavailable')
    result['backend']['cadquery'] = version
    reference = np.array(source['selected']['nominal_edge_stress_pa'])
    scale = np.max(np.abs(reference))
    if scale == 0:
        raise ValueError('A zero-load cycle has no stress comparison scale')
    for divisions in spec['mesh_divisions']:
        folder = out / f'div-{divisions}'
        folder.mkdir()
        job = _job(source, step, spec['material'], folder, divisions)
        (folder / 'worker-request.json').write_bytes(canonical(job))
        run = run_worker('structural', 'fem_solid.py', job, spec['timeout_s'])
        raw = run.pop('output', {})
        (folder / 'worker-result.json').write_bytes(canonical(raw))
        level = {'divisions': divisions, 'worker': run, 'files': folder.name}
        levels.append(level)
        if run['status'] != 'executed':
            return finish('backend_' + run['status'])
        if raw['status'] != 'solved':
            return finish('solver_failed')
        result['backend']['structural'] = raw['backend']
        level['mesh'] = raw['mesh']
        try:
            level['stress'] = _measure(raw, source['dimensions_m'][1])
        except (ValueError, np.linalg.LinAlgError) as exc:
            level['reason'] = str(exc)
            return finish('stress_reduction_failed')
        gate(f'div{divisions}_load_force', math.hypot(*raw['load_resultant_n']), 'force_n')
        gate(f'div{divisions}_load_moment', math.hypot(*raw['load_moment_origin_nm']), 'moment_nm')
        gate(f'div{divisions}_gauge_reaction', raw['max_constraint_reaction_component_n'], 'gauge_n')
    coarse, fine = [np.asarray(level['stress']['edge_stress_pa']) for level in levels]
    gate('midsection_stress_error', float(np.max(np.abs(fine - reference)) / scale), 'stress_error_rel')
    gate('midsection_stress_refinement', float(np.max(np.abs(fine - coarse)) / scale), 'stress_refinement_rel')
    return finish('checks_passed' if all(c['passed'] for c in checks) else 'checks_failed')
