"""Realize the typed planar IR's existing homogeneous mass proxies as STEP solids."""
import math

from .compiler import export_solids, part
from .rotary_support import spindle_shape


def _section(component, material):
    kind, params = component['kind'], component['params']
    if kind in ('motor', 'gear_stage'):
        return 'rotor', material['rotor_radius_m'], 0., 0., material['rotor_thickness_m'], 0.
    if kind in ('crank', 'rod', 'rocker'):
        key = 'radius_m' if kind == 'crank' else 'length_m'
        return 'slider', 0., params[key], material['link_width_m'], material['link_thickness_m'], 0.
    width = material['slider_width_m']
    height = material['slider_height_m']
    thickness = material['slider_thickness_m']
    if kind == 'slider':
        return 'slider', 0., width, height, thickness, 0.
    if kind == 'yoke':
        return 'yoke', params['slot_length_m'], width, height, thickness, params['pin_diameter_m']
    raise ValueError('No solid for body kind ' + kind)


def export_winner(result, folder):
    """Check analytic equivalence before exporting, then measure the imported STEP."""
    from .ir import compile_design

    winner = result['winner']
    design, material = winner['design'], result['spec']['material']
    graph, outputs = compile_design(design, material)
    if graph != winner['mechanism'] or outputs != winner['outputs']:
        raise RuntimeError('Typed design no longer matches the graph sent for verification')
    components = {c['id']: c for c in design['components']}
    props, shapes = {}, {}
    for body in graph['bodies']:
        name = body['id']
        component = components[name]
        record = body.get('material')
        density = material['density_kg_m3'] if record is None else record['density_kg_m3']
        if 'spindle' in component:
            measured, shape = spindle_shape(material['rotor_radius_m'], material['rotor_thickness_m'],
                                           component['spindle'], density)
        else:
            measured, shape = part(*_section(component, material), density)
        for key in ('mass_kg', 'inertia_kg_m2'):
            if not math.isclose(body[key], measured[key], rel_tol=1e-8):
                raise RuntimeError('Analytic and solid mass properties disagree: ' + name)
        props[name] = {**measured, 'geometry': component['kind'], 'density_kg_m3': density}
        if 'spindle' in body:
            props[name]['spindle'] = body['spindle']
        if record is not None:
            props[name]['material'] = record
        shapes[name] = shape
    files = {b['id']: f'part-{i:03d}.step' for i, b in enumerate(graph['bodies'], 1)}
    step = export_solids(graph, props, shapes, folder, part_files=files)
    winner['properties'] = props
    return step
