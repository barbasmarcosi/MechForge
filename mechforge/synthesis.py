"""E060: typed-graph grammar for mechanism architectures (E022). Deterministic, IR-native.

Productions over the IR port vocabulary (ir.PORTS), the same one ir.search evaluates:

  P1  motor            -> one rotary shaft                      (exactly one per design)
  P2  shaft -> shaft   via gear_stage, signed speed ratio in R, chain length <= depth_max
  P3  shaft -> crank -> one pin
  P4  bare crank pin -> rod -> pin                            (at most one rod per pin)
  P5  bare crank pin -> yoke
  P6  pin carrying a rod -> slider
  P7  crank pin via coupler -> rocker
  P8  shaft -> functional rotary output

An architecture combines a chain of stage ratios with a compatible converter per output.
Linear reciprocation can declare several converter domains. Chains are shared by identical prefix, so two
outputs may sit at different depths of one drive tree - stage chains in series, which the
E045/E052 baseline cannot enumerate (its own limitation text says so).

Everything the grammar builds is validated by ir.check(); dimensional evaluation reuses
ir.measure and ir.verify, the same acceptance path E045/E052 were verified with. Nothing here
re-derives physics.
"""
import itertools
import json
import math
import time
from pathlib import Path

import numpy as np

from . import ir
from .planar import Mechanism
from .rotary_support import validate_profiles
from .run import canonical, digest
from .speed_ratio import HorizonError, window


def validate_fields(design):
    """Reject unconsumed fields at the typed machine boundary."""
    def keys(value, required, optional=()):
        if not isinstance(value, dict):
            raise ValueError('Expected a typed design object')
        missing = required - value.keys()
        extra = value.keys() - required - set(optional)
        if missing:
            raise KeyError(', '.join(sorted(missing)))
        if extra:
            raise NotImplementedError('Unrecognized typed fields ' + ', '.join(sorted(extra)))

    keys(design, {'schema_version', 'requirement', 'grammar', 'material', 'samples_per_output_cycle',
                  'verify_tolerances'}, {'max_candidates', 'component_materials', 'rotary_supports', 'physical_topology'})
    req = design['requirement']
    keys(req, {'motor_rpm', 'outputs', 'peak_torque_nm_max'}, {'simulation_duration_s'})
    ir._num(req['peak_torque_nm_max'], positive=True)
    keys(design['grammar'], {'depth_max', 'stage_ratios', 'stage_spacing_m'})
    ir._num(design['grammar']['stage_spacing_m'], positive=True)
    keys(design['material'], {'density_kg_m3', 'link_width_m', 'link_thickness_m', 'rotor_radius_m',
                              'rotor_thickness_m', 'slider_width_m', 'slider_height_m', 'slider_thickness_m'})
    for value in design['material'].values():
        ir._num(value, positive=True)
    keys(design['verify_tolerances'], {'pose', 'torque_nm'})
    for value in design['verify_tolerances'].values():
        ir._num(value, positive=True)
    if not isinstance(req['outputs'], list) or not req['outputs']:
        raise ValueError('Declare at least one typed output')
    if 'physical_topology' in design:
        topology = design['physical_topology']
        keys(topology, {'rod_bodies', 'revolute_pairs'}, {'slot_pairs'})
        if (not isinstance(topology['rod_bodies'], list)
                or any(not isinstance(name, str) or not name for name in topology['rod_bodies'])
                or any(not isinstance(pairs, list) or any(not isinstance(pair, list) or len(pair) != 2
                       or any(not isinstance(name, str) or not name for name in pair) for pair in pairs)
                       for pairs in (topology['revolute_pairs'], topology.get('slot_pairs', [])))):
            raise ValueError('Invalid physical topology constraints')
    for output in req['outputs']:
        if not isinstance(output, dict):
            raise ValueError('Expected a typed output object')
        kind = output['kind']
        common = {'kind', 'id'}
        if kind == 'rotary_output':
            keys(output, common | {'speed_rpm', 'load_torque_nm'})
            continue
        if kind == 'rocker':
            keys(output, common | {'radius_m', 'rod_m', 'pivot_options_m', 'rocker_length_m', 'branch',
                                   'stroke_rad', 'cycles_per_motor_rev', 'load_wrench_com'})
            interval = output['stroke_rad']
            ir._num(output['cycles_per_motor_rev'], positive=True)
        elif kind in ('slider', 'yoke', 'linear_reciprocating'):
            geometry = {'converter_options'} if kind == 'linear_reciprocating' else _converter_fields(kind)
            keys(output, common | geometry | {'radius_m', 'axis_options_rad', 'stroke_m', 'strokes_per_min'},
                 {'load_n', 'load_wrench_com'})
            loads = {'load_n', 'load_wrench_com'} & output.keys()
            if not loads:
                raise KeyError('load_n or load_wrench_com')
            if len(loads) != 1:
                raise ValueError('Declare one load representation per output')
            interval = output['stroke_m']
            ir._num(output['strokes_per_min'], positive=True)
            if kind == 'linear_reciprocating':
                _converter_variants(output)
        else:
            raise NotImplementedError('Unsupported typed output ' + str(kind))
        keys(interval, {'min', 'max'})
        low, high = (ir._num(interval[k]) for k in ('min', 'max'))
        if not 0 <= low <= high:
            raise ValueError('Expected finite, ordered nonnegative stroke bounds')
        if 'load_wrench_com' in output:
            if not isinstance(output['load_wrench_com'], list) or len(output['load_wrench_com']) != 3:
                raise ValueError('Expected a three-component COM wrench')
            for value in output['load_wrench_com']:
                ir._num(value)
        else:
            ir._num(output['load_n'])


def chains(depth_max, ratios):
    """Every stage-ratio sequence of length 0..depth_max from the declared ratio set."""
    seqs, frontier = [()], [()]
    for _ in range(int(depth_max)):
        frontier = [c + (r,) for c in frontier for r in ratios]
        seqs += frontier
    return seqs


def _converter_fields(kind):
    return {'rod_m'} if kind == 'slider' else {'slot_length_m', 'pin_diameter_m'}


def _converter_variants(output):
    if output['kind'] != 'linear_reciprocating':
        return (output,)
    choices = output['converter_options']
    if not isinstance(choices, dict) or not choices or not choices.keys() <= {'slider', 'yoke'}:
        raise ValueError('Declare slider or yoke converter domains for linear reciprocation')
    shared = {key: value for key, value in output.items() if key != 'converter_options'}
    variants = []
    for key in ('radius_m', 'axis_options_rad'):
        values = output[key]
        if not isinstance(values, list) or not values:
            raise ValueError(f'Declare a nonempty {key} domain')
        for value in values:
            ir._num(value, positive=key == 'radius_m')
    for kind, geometry in sorted(choices.items()):
        if not isinstance(geometry, dict) or geometry.keys() != _converter_fields(kind):
            raise ValueError(f'Unexpected geometry fields for {kind} converter')
        if kind == 'slider':
            lengths = geometry['rod_m']
            if not isinstance(lengths, list) or not lengths:
                raise ValueError('Declare a nonempty rod_m domain')
            for value in lengths:
                ir._num(value, positive=True)
        else:
            for value in geometry.values():
                ir._num(value, positive=True)
        variants.append({**shared, **geometry, 'kind': kind})
    return variants


def _dimension_count(output):
    if output['kind'] == 'rotary_output':
        return 1
    axes = output['pivot_options_m'] if output['kind'] == 'rocker' else output['axis_options_rad']
    rods = 1 if output['kind'] == 'yoke' else len(output['rod_m'])
    return len(axes) * rods * len(output['radius_m'])


def _product(chain):
    return math.prod(ir.speed_ratio(value) for value in chain)


def _ratio_token(value):
    speed = ir.speed_ratio(value)
    if type(speed) is float:
        return repr(speed)
    if speed.denominator == 1:
        return str(speed.numerator)
    return f'{speed.numerator}over{speed.denominator}'


def assemble(req, combo, grammar):
    """One typed design: shared stages by identical chain prefix, one converter per output."""
    spacing = grammar['stage_spacing_m']
    comps = [{'id': 'motor', 'kind': 'motor', 'params': {'position_m': [0., 0.]}}]
    conns = []
    stage_nodes = {}
    for output, chain in zip(req['outputs'], combo):
        src = ['motor', 'shaft']
        tokens = []
        for ratio in chain:
            tokens.append(_ratio_token(ratio))
            node = 'stage_' + '_'.join(tokens)
            if node not in stage_nodes:
                stage_nodes[node] = len(stage_nodes) + 1
                comps.append({'id': node, 'kind': 'gear_stage',
                              'params': {'ratio': ratio, 'position_m': [0., -spacing * stage_nodes[node]]}})
                conns.append({'from': src, 'to': [node, 'in']})
            src = [node, 'out']
        name = output['id']
        if output['kind'] == 'rotary_output':
            comps.append({'id': name, 'kind': 'rotary_output', 'params': {}})
            conns.append({'from': src, 'to': [name, 'in']})
            continue
        crank = {'id': 'crank_' + name, 'kind': 'crank',
                 'params': {'radius_m': output['radius_m'][0], 'phase_rad': 0.}}
        comps.append(crank)
        conns.append({'from': src, 'to': ['crank_' + name, 'shaft']})
        if output['kind'] == 'yoke':
            comps.append({'id': name, 'kind': 'yoke',
                          'params': {'axis_rad': output['axis_options_rad'][0], 'slot_length_m': output['slot_length_m'],
                                     'pin_diameter_m': output['pin_diameter_m']}})
            conns.append({'from': ['crank_' + name, 'pin'], 'to': [name, 'pin']})
        elif output['kind'] == 'rocker':
            comps += [{'id': 'rod_' + name, 'kind': 'rod', 'params': {'length_m': output['rod_m'][0]}},
                      {'id': name, 'kind': 'rocker', 'params': {'pivot_m': output['pivot_options_m'][0],
                                                                'length_m': output['rocker_length_m'],
                                                                'branch': output['branch']}}]
            conns += [{'from': ['crank_' + name, 'pin'], 'to': ['rod_' + name, 'a']},
                      {'from': ['rod_' + name, 'b'], 'to': [name, 'pin']}]
        else:
            comps += [{'id': 'rod_' + name, 'kind': 'rod', 'params': {'length_m': output['rod_m'][0]}},
                      {'id': name, 'kind': 'slider', 'params': {'axis_rad': output['axis_options_rad'][0]}}]
            conns += [{'from': ['crank_' + name, 'pin'], 'to': ['rod_' + name, 'a']},
                      {'from': ['rod_' + name, 'b'], 'to': [name, 'pin']}]
    return {'components': comps, 'connections': conns}


def topologies(req, grammar):
    """Every per-output chain assignment, as typed designs, deduplicated canonically.

    The key covers components and connections: two chain assignments can place the same
    stage component at the same slot while feeding different cranks, and those are different
    architectures.
    """
    per_output = [chains(grammar['depth_max'], grammar['stage_ratios']) for _ in req['outputs']]
    seen, designs = set(), []
    for combo in itertools.product(*per_output):
        design = assemble(req, combo, grammar)
        key = (tuple(sorted((c['id'], c['kind'], json.dumps(c['params'], sort_keys=True)) for c in design['components'])),
               tuple(sorted((e['from'][0] + '.' + e['from'][1], e['to'][0] + '.' + e['to'][1])
                            for e in design['connections'])))
        if key in seen:
            continue
        seen.add(key)
        designs.append(design)
    return designs


def _grids(req):
    per_output = []
    for o in req['outputs']:
        if o['kind'] == 'rotary_output':
            per_output.append([{}])
        elif o['kind'] == 'rocker':
            per_output.append([{'radius_m': r, 'rod_m': L, 'pivot_m': p}
                               for r in o['radius_m'] for L in o['rod_m'] for p in o['pivot_options_m']])
        else:
            rods = [None] if o['kind'] == 'yoke' else o['rod_m']
            per_output.append([{'radius_m': r, 'rod_m': L, 'axis_rad': ax}
                               for r in o['radius_m'] for L in rods for ax in o['axis_options_rad']])
    return per_output


def evaluate(design, material, req, samples, physical=None):
    """Dimensional candidates for one architecture, gated and verified on the IR acceptance path."""
    rows = []
    for dims in itertools.product(*_grids(req)):
        patched = json.loads(json.dumps(design))
        axis = {}
        for output, patch in zip(req['outputs'], dims):
            if output['kind'] == 'rotary_output':
                continue
            name = output['id']
            axis[name] = patch.get('axis_rad', 0.)
            for comp in patched['components']:
                if comp['id'] == 'crank_' + name:
                    comp['params']['radius_m'] = patch['radius_m']
                elif comp['id'] == 'rod_' + name:
                    comp['params']['length_m'] = patch['rod_m']
                elif comp['id'] == name:
                    if output['kind'] == 'rocker':
                        comp['params']['pivot_m'] = patch['pivot_m']
                    else:
                        comp['params']['axis_rad'] = patch['axis_rad']
        row = {'chains': None, 'dims': [dict(p) for p in dims]}
        try:
            graph, outputs = ir.compile_design(patched, material)
            if physical:
                rods = {c['id'] for c in patched['components'] if c['kind'] == 'rod'}
                joints = {(j['a'], j['b']) for j in graph['joints'] if j['kind'] == 'revolute'}
                failures = [f'required_rod:{name}' for name in physical['rod_bodies'] if name not in rods]
                failures.extend(f'required_revolute:{a}->{b}' for a, b in physical['revolute_pairs']
                                if (a, b) not in joints)
                slots = {(j['a'], j['b']) for j in graph['joints'] if j['kind'] == 'point_on_line'}
                failures.extend(f'required_slot:{a}->{b}' for a, b in physical.get('slot_pairs', [])
                                if (a, b) not in slots)
                if failures:
                    rows.append({**row, 'failures': failures})
                    continue
            case_rpm = req['motor_rpm']
            horizon, count = window(graph, case_rpm, samples, req.get('simulation_duration_s'))
            if not horizon['periodic'] and any(o['kind'] != 'rotary_output' for o in req['outputs']):
                raise HorizonError('unsupported', 'Nonperiodic stroke and rocker requirements are unsupported')
            loads = []
            for o in req['outputs']:
                if o['kind'] == 'rotary_output':
                    shaft = next(item['body'] for item in outputs if item['id'] == o['id'])
                    loads.append({'body': shaft, 'wrench_com': [0., 0., o['load_torque_nm']]})
                elif 'load_wrench_com' in o:
                    loads.append({'body': o['id'], 'wrench_com': list(o['load_wrench_com'])})
                else:
                    loads.append({'body': o['id'], 'wrench_com': [o['load_n'] * math.cos(axis[o['id']]),
                                                                  o['load_n'] * math.sin(axis[o['id']]), 0.]})
            case = {'id': 'requirement', 'rpm': case_rpm, 'loads': loads}
            rep = ir.measure(graph, outputs, case, count, horizon=horizon)
            failures = []
            for o in req['outputs']:
                m = dict(rep['outputs'][o['id']])
                if o['kind'] == 'rotary_output':
                    if not all(math.isclose(speed, o['speed_rpm'], rel_tol=1e-10, abs_tol=1e-9)
                               for speed in m['speed_range_rpm']):
                        failures.append(o['id'] + ':speed')
                    continue
                if o['kind'] == 'rocker':
                    if not math.isclose(m['cycles_per_motor_rev'], o['cycles_per_motor_rev'], rel_tol=1e-10):
                        failures.append(o['id'] + ':frequency')
                    if not o['stroke_rad']['min'] <= m['stroke_rad'] <= o['stroke_rad']['max']:
                        failures.append(o['id'] + ':stroke')
                    continue
                exact = next(out for out in outputs if out['id'] == o['id'])
                # Centered converter: dead centres need not land on samples, so use the exact 2r stroke.
                m['stroke_m'] = 2 * exact['radius_m']
                if not math.isclose(m['strokes_per_min'], o['strokes_per_min'], rel_tol=1e-10):
                    failures.append(o['id'] + ':frequency')
                if not o['stroke_m']['min'] <= m['stroke_m'] <= o['stroke_m']['max']:
                    failures.append(o['id'] + ':stroke')
            if rep['peak_torque_nm'] > req['peak_torque_nm_max']:
                failures.append('peak_torque')
            row.update(design=patched, graph=graph, outputs=outputs, case=case, samples=count, horizon=horizon,
                       metrics={k: rep[k] for k in ('peak_torque_nm', 'moving_mass_kg', 'outputs')},
                       failures=failures)
        except HorizonError as exc:
            rows.append({**row, 'failures': [exc.status], 'error': str(exc)})
            continue
        except (ValueError, np.linalg.LinAlgError) as exc:
            rows.append({**row, 'failures': ['compile_or_solve'], 'error': str(exc)[:300]})
            continue
        rows.append(row)
    return rows


def build(request, out, *, max_finalists=None):
    start = time.perf_counter()
    spec = request
    if spec['schema_version'] != 1:
        raise ValueError('Unsupported synthesis schema')
    req, grammar = spec['requirement'], spec['grammar']
    supports = spec.get('rotary_supports', {})
    if 'rotary_supports' in spec:
        validate_profiles(supports)
    materials = spec.get('component_materials', {})
    if not isinstance(materials, dict) or not materials.keys() <= ir.PORTS.keys() - {'rotary_output'}:
        raise ValueError('Material overrides require typed physical component kinds')
    by_material_id = {}
    for record in materials.values():
        ir.material_record(record)
        if by_material_id.setdefault(record['id'], record) != record:
            raise ValueError('Material identity resolves to conflicting declarations')
    tol = spec['verify_tolerances']
    samples = spec['samples_per_output_cycle']
    if type(samples) is not int or not 72 <= samples <= 360:
        raise ValueError('samples_per_output_cycle in 72..360')
    if type(grammar['depth_max']) is not int or not 1 <= grammar['depth_max'] <= 3:
        raise ValueError('depth_max in 1..3')
    tokens = [_ratio_token(value) for value in grammar['stage_ratios']]
    if 'simulation_duration_s' in req:
        ir._num(req['simulation_duration_s'], positive=True)
    if any(ir.speed_ratio(value) == 1 for value in grammar['stage_ratios']) or len(tokens) != len(set(tokens)):
        raise ValueError('Grammar requires distinct non-unit stage ratios')
    outputs = req['outputs']
    rpm = ir._num(req['motor_rpm'], positive=True)
    if not outputs or len({o['id'] for o in outputs}) != len(outputs):
        raise ValueError('Expected distinct functional outputs')
    for o in outputs:
        if o['kind'] == 'rotary_output':
            if set(o) != {'kind', 'id', 'speed_rpm', 'load_torque_nm'}:
                raise ValueError('Rotary output requires signed speed_rpm and signed load_torque_nm')
            if not ir._num(o['speed_rpm']):
                raise ValueError('Rotary speed must be nonzero')
            ir._num(o['load_torque_nm'])
            continue
        if o['kind'] not in ('slider', 'yoke', 'rocker', 'linear_reciprocating'):
            raise ValueError('Unsupported converter kind')
        if o['kind'] == 'rocker':
            if o['branch'] not in (-1, 1):
                raise ValueError('Rocker branch must be -1 or 1')
            if not o['stroke_rad']['min'] <= o['stroke_rad']['max']:
                raise ValueError('Invalid rocker stroke interval')
            continue
        ir._num(o['strokes_per_min'], positive=True)
    # Limit both the topology product and its dimensional expansion before materializing either.
    budget = spec.get('max_candidates', 10000)
    if type(budget) is not int or not 1 <= budget <= 10000:
        raise ValueError('max_candidates must be in 1..10000')
    topology_count = sum(len(tokens)**depth for depth in range(grammar['depth_max'] + 1)) ** len(outputs)
    variants = [_converter_variants(o) for o in outputs]
    dimensions = [_dimension_count(variant) for choices in variants for variant in choices]
    if not all(dimensions):
        raise ValueError('Each output requires a nonempty dimensional grid')
    total = topology_count * math.prod(sum(_dimension_count(o) for o in choices) for choices in variants)
    if total > budget:
        raise ValueError('Candidate budget exceeded')
    rows = []
    design_count = 0
    t0 = time.perf_counter()
    for selection in itertools.product(*variants):
        variant_req = {**req, 'outputs': selection}
        designs = topologies(variant_req, grammar)
        design_count += len(designs)
        converters = {original['id']: selected['kind'] for original, selected in zip(outputs, selection)
                      if original['kind'] == 'linear_reciprocating'}
        rows.extend(_evaluate_topologies(designs, variant_req, spec['material'], samples, materials, supports,
                                         converters, spec.get('physical_topology')))
    feasible = sorted((r for r in rows if not r['failures']), key=lambda r: r['metrics']['moving_mass_kg'])
    verified = []
    for r in feasible:
        try:
            sim = Mechanism({**r['graph'], 'loads': r['case']['loads']}).simulate(
                req['motor_rpm'], r['samples'], **r['horizon'])
            v = ir.verify(r['graph'], r['outputs'], r['case'], sim['rows'])
        except (ValueError, np.linalg.LinAlgError) as exc:
            r['verification'] = {'failures': ['verification_solve'], 'error': str(exc)}
            continue
        fails = []
        if v['max_pose_error'] > tol['pose']:
            fails.append('pose')
        if v['max_torque_error_nm'] > tol['torque_nm']:
            fails.append('torque')
        if v['peak_torque_nm'] > req['peak_torque_nm_max']:
            fails.append('closed_form_peak_torque')
        for o in req['outputs']:
            co = v['outputs'][o['id']]
            if o['kind'] == 'rotary_output':
                if not math.isclose(co['speed_rpm'], o['speed_rpm'], rel_tol=1e-10, abs_tol=1e-9):
                    fails.append(o['id'] + ':closed_form_speed')
                continue
            if o['kind'] == 'rocker':
                if not o['stroke_rad']['min'] <= co['stroke_rad'] <= o['stroke_rad']['max']:
                    fails.append(o['id'] + ':closed_form_stroke')
                if not math.isclose(co['cycles_per_motor_rev'], o['cycles_per_motor_rev'], rel_tol=1e-10):
                    fails.append(o['id'] + ':closed_form_frequency')
                continue
            if not o['stroke_m']['min'] <= co['stroke_m'] <= o['stroke_m']['max']:
                fails.append(o['id'] + ':closed_form_stroke')
            if not math.isclose(co['cycles_per_motor_rev'] * rpm, o['strokes_per_min'], rel_tol=1e-10):
                fails.append(o['id'] + ':closed_form_frequency')
        r['verification'] = {k: v[k] for k in ('max_pose_error', 'max_torque_error_nm', 'outputs')}
        r['verification']['failures'] = fails
        if not fails:
            verified.append(r)
    finalists = []
    if max_finalists is not None:
        for row in verified[:max_finalists]:
            finalists.append({**row, 'mechanism': row['graph'], 'cases': [
                {'id': row['case']['id'], 'metrics': row['metrics'], 'failures': []},
            ]})
            del finalists[-1]['graph']
    for r in rows:
        r.pop('graph', None)
    winner = verified[0] if verified else None
    report = {'schema_version': 1, 'grammar': grammar,
              'summary': {'topologies': design_count, 'candidates': len(rows),
                          'feasible': len(feasible), 'verified': len(verified),
                          'evaluation_wall_s': time.perf_counter() - t0, 'wall_s': time.perf_counter() - start},
              'candidates': rows, 'winner': winner,
              'verified': [{'chains': r['chains'], 'dims': r['dims'], 'metrics': r['metrics'],
                            'verification': r['verification']} for r in verified],
              'source_sha256': digest(Path(__file__).read_bytes().replace(b'\r\n', b'\n')),
              'limitations': ['Chains are shared by identical prefix; cranks sit at their feeding shaft with phase 0, '
                              'as in the baseline. Analytic mass proxies, ideal joints, constant speed, sampled peaks.',
                              'No contact, strength, clearance or bearing checks here; E060 covers architecture search only.',
                              'The finite declared space is enumerated exhaustively: the winner is the best in that space.']}
    if max_finalists is not None:
        report.update(winner=finalists[0] if finalists else None, finalists=finalists,
                      backend={'numpy': np.__version__}, spec=spec)
    if out is not None:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=False)
        (out / 'result.json').write_bytes(canonical(report))
    return report


def _evaluate_topologies(designs, req, material, samples, materials, supports, converters, physical):
    rpm = req['motor_rpm']

    def _cycles(output, chain):
        speed = _product(chain)
        if output['kind'] == 'rotary_output':
            return math.isclose(speed * rpm, output['speed_rpm'], rel_tol=1e-10, abs_tol=1e-9)
        if output['kind'] == 'rocker':
            return math.isclose(abs(speed), output['cycles_per_motor_rev'], rel_tol=1e-10)
        return math.isclose(abs(speed) * rpm, output['strokes_per_min'], rel_tol=1e-10)

    for design in designs:
        kinds = {component['kind'] for component in design['components']}
        for component in design['components']:
            kind = component['kind']
            if kind in materials:
                component['material'] = materials[kind]
            if kind in supports:
                component['spindle'] = supports[kind]
        chains_i = _chains_of(design, req)
        metadata = {'chains': [list(chain) for chain in chains_i]}
        if converters:
            metadata['converters'] = converters
        failures = []
        if not supports.keys() <= kinds:
            failures.append('required_rotary_support_kind')
        elif not all(_cycles(output, chain) for output, chain in zip(req['outputs'], chains_i)):
            failures.append('frequency')
        if failures:
            for dims in itertools.product(*_grids(req)):
                yield {**metadata, 'dims': list(dims), 'failures': failures}
        else:
            for row in evaluate(design, material, req, samples, physical):
                yield {**row, **metadata}


def search(spec):
    """Run-task adapter retaining the complete graph for ranked machine finalists."""
    limit = spec.get('max_finalists', 1)
    if type(limit) is not int or not 1 <= limit <= 8:
        raise ValueError('max_finalists must be in 1..8')
    design = {k: v for k, v in spec.items() if k != 'max_finalists'}
    validate_fields(design)
    return build(design, None, max_finalists=limit)


def _chains_of(design, req):
    """The per-output stage chains of an assembled design, by following its connections."""
    _, source, _, _ = ir.check(design)
    out = []
    for o in req['outputs']:
        terminal = (o['id'], 'in') if o['kind'] == 'rotary_output' else ('crank_' + o['id'], 'shaft')
        node = source[terminal][0]
        chain = []
        while node != 'motor':
            ratio = next(c['params']['ratio'] for c in design['components'] if c['id'] == node)
            chain.append(ratio)
            node = source[(node, 'in')][0]
        out.append(tuple(reversed(chain)))
    return out


if __name__ == '__main__':
    import sys
    result = build(json.loads(Path(sys.argv[1]).read_bytes()), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    print(json.dumps(result['summary'], indent=1))
    if result['winner']:
        w = result['winner']
        print('winner chains', w['chains'], 'mass', round(w['metrics']['moving_mass_kg'], 6),
              'peak torque', round(w['metrics']['peak_torque_nm'], 6))
