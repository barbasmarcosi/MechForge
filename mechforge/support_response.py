"""Bound local support response under declared two-station secant stiffness (SI)."""
import json
import math

from .functional_clearance import search as clearance
from .ir import _num
from .run import canonical, digest


LIMITATIONS = [
    'Conditional quasistatic envelope under supplied continuous reaction caps and lower secant stiffness.',
    'Verified dynamics still use ideal joints. The sampled reactions check consistency with the supplied caps.',
    'The model allows clearance take-up and contact. It uses the small-rotation branch between two support stations.',
    'Distributed contact, fatigue and feedback from support motion into the reactions remain outside this model.',
]
_FIELDS = {'stiffness_lower_n_m', 'force_upper_n', 'stiffness_source', 'force_source', 'tolerance_m',
           'max_center_shift_m', 'max_tilt_rad', 'max_elastic_travel_m', 'min_unloaded_gap_m'}
_TOLERANCE = {'moving_m', 'fixed_m', 'relative_uncertainty_m', 'fixed_mount_motion_m'}


def validate_config(config):
    if not isinstance(config, dict) or not config:
        raise ValueError('Declare response models keyed by supported body')
    for name, row in config.items():
        if type(name) is not str or not name.strip() or not isinstance(row, dict) or row.keys() != _FIELDS:
            raise ValueError('Expected body identity, stiffness, load envelope, tolerances and response limits')
        for key in ('stiffness_source', 'force_source'):
            if type(row[key]) is not str or not row[key].strip():
                raise ValueError('Response stiffness and continuous force bounds require sources')
        for key in ('stiffness_lower_n_m', 'force_upper_n'):
            if not isinstance(row[key], list) or len(row[key]) != 2:
                raise ValueError('Declare values for each of the two support stations')
            for value in row[key]:
                _num(value, positive=True)
        for key in ('max_center_shift_m', 'max_tilt_rad', 'max_elastic_travel_m', 'min_unloaded_gap_m'):
            _num(row[key], positive=True)
        if row['max_tilt_rad'] >= math.pi/2:
            raise ValueError('Supported tilt limits must lie on the small-rotation branch')
        tol = row['tolerance_m']
        if not isinstance(tol, dict) or tol.keys() != _TOLERANCE:
            raise ValueError('Declare moving and fixed tolerances, relative uncertainty and mount motion')
        if any(_num(value) < 0 for value in tol.values()):
            raise ValueError('Support tolerances and uncertainty must be nonnegative')


def _measure(support, linear):
    if linear:
        nominal = support['nominal_gap_lower_bound_m']
        measured = [max(gaps) for gaps in support['cad_gaps_at_travel_limits_and_initial_m']]
        stations = support['configuration']['reaction_span_m']
        loads = support['loads']
        sample_forces = [[abs(action['normal_force_on_rail_n']) for action in row['rail_actions']]
                         for case in loads for row in case['samples']]
        fixed = [part['id'] for part in support['rail_parts']]
    else:
        nominal = support['nominal_radial_gap_lower_bound_m']
        measured = support['cad_distances_m']
        first, second = support['sleeve_centers_z_m']
        stations = abs(second-first)
        loads = support['reactions']
        sample_forces = [[math.hypot(*force) for force in row['forces_on_sleeves_n']]
                         for case in loads for row in case['samples']]
        fixed = [part['id'] for part in support['sleeves']]
    if not sample_forces or stations <= 0 or any(len(row) != 2 for row in sample_forces):
        raise ValueError('Expected verified sampled reactions at two distinct support stations')
    return nominal, max(measured)+support['readback_allowance_m'], stations, sample_forces, fixed


def _fit(body, fixed, model, source, nominal):
    tolerance = model['tolerance_m']
    return clearance({
        'schema_version': 1, 'frame': body + ':support', 'nominal_source': source,
        'nominal_lower_bound_m': nominal, 'required_minimum_m': model['min_unloaded_gap_m'],
        'separating_normal': None, 'load_cases': [{
            'id': 'unloaded_dimensional_envelope', 'load_source': 'Unloaded fit',
            'response_source': 'Declared dimensional tolerance envelope',
            'relative_uncertainty_m': tolerance['relative_uncertainty_m'],
            'features': [{'id': body, 'translation_m': [0., 0., 0.], 'rotation_rad': 0., 'radius_m': 0.,
                          'deformation_m': 0., 'tolerance_m': tolerance['moving_m']},
                         {'id': '/'.join(fixed), 'translation_m': [0., 0., 0.], 'rotation_rad': 0., 'radius_m': 0.,
                          'deformation_m': 0., 'tolerance_m': tolerance['fixed_m']}],
        }],
    })


def _one(support, model, source, linear):
    body = support['body']
    nominal, nominal_upper, span, samples, fixed = _measure(support, linear)
    tolerance = model['tolerance_m']
    observed = [max(pair[i] for pair in samples) for i in range(2)]
    forces = model['force_upper_n']
    stiffness = model['stiffness_lower_n_m']
    overshoot = any(a > b for a, b in zip(observed, forces))
    elastic = [force/k for force, k in zip(forces, stiffness)]
    mount = tolerance['fixed_mount_motion_m']
    takeup = nominal_upper + sum(tolerance[key] for key in ('moving_m', 'fixed_m', 'relative_uncertainty_m'))
    station_motion = [takeup+e+mount for e in elastic]
    center = sum(station_motion)/2
    tilt_measure = sum(station_motion)/span
    tilt = math.asin(tilt_measure) if tilt_measure < 1 else None
    fit = _fit(body, fixed, model, source, nominal)
    failures = [key for key, passed in {
        'supplied_load_caps': not overshoot,
        'elastic_travel': max(elastic) <= model['max_elastic_travel_m'],
        'center_shift': center <= model['max_center_shift_m'],
        'tilt': tilt is not None and tilt <= model['max_tilt_rad'],
    }.items() if not passed]
    status = ('failed' if overshoot else 'verification_pending'
              if failures or fit['summary']['status'] != 'verified_bound' else 'verified')
    return {'body': body, 'fixed_parts': fixed, 'source': source, 'model': model, 'status': status,
            'failures': failures, 'unloaded_fit': fit, 'station_spacing_m': span, 'samples': len(samples),
            'observed_peak_force_n': observed,
            'sampled_elastic_upper_m': [force/k for force, k in zip(observed, stiffness)],
            'elastic_travel_upper_m': elastic, 'clearance_takeup_upper_m': takeup,
            'station_motion_upper_m': station_motion, 'center_shift_upper_m': center,
            'tilt_upper_rad': tilt}


def analyze(out, config, prerequisites):
    rows, sources, used = [], {}, set()
    for stage in prerequisites:
        path = stage['evidence']
        raw = (out / path).read_bytes()
        sources[path] = digest(raw)
        report = json.loads(raw)
        linear = stage['stage'] == 'linear_guides'
        for support in report['guides' if linear else 'supports']:
            body = support['body']
            if body in used or body not in config or support['status'] != 'verified':
                raise ValueError('Each local support must have exactly one verified response input')
            used.add(body)
            rows.append(_one(support, config[body], path, linear))
    if used != config.keys():
        raise ValueError('Response models must cover exactly the materialized support bodies')
    states = {row['status'] for row in rows}
    status = next((item for item in ('failed', 'verification_pending') if item in states), 'verified')
    folder = out / 'support-response'
    folder.mkdir()
    path = folder / 'result.json'
    path.write_bytes(canonical({'schema_version': 1, 'status': status, 'sources_sha256': sources,
                                'source_stages': prerequisites,
                                'supports': rows, 'limitations': LIMITATIONS}))
    return status, path.relative_to(out).as_posix()
