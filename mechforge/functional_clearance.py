"""Conservative gap checks from paired feature envelopes in a shared frame (SI)."""
import math


LIMITATIONS = [
    'Bounds apply over the load cases and feature envelopes declared by the caller.',
    'The support, displacement and deformation envelopes require separate evidence.',
    'A shortfall in a sufficient lower bound leaves clearance unresolved.',
]
FEATURE_FIELDS = {'id', 'translation_m', 'rotation_rad', 'radius_m', 'deformation_m', 'tolerance_m'}


def _fields(value, fields):
    if not isinstance(value, dict) or value.keys() != fields:
        raise ValueError('Expected fields: ' + ', '.join(sorted(fields)))


def _label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Expected a nonempty identifier or source')
    return value


def _number(value, lower=0., upper=math.inf):
    if type(value) not in (int, float) or not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError('Value outside the declared finite range')
    return float(value)


def _vector(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError('Expected a three-component vector')
    return [_number(entry, -math.inf) for entry in value]


def _feature(value, missing):
    _fields(value, FEATURE_FIELDS)
    feature = _label(value['id'])
    data = {}
    for key in sorted(FEATURE_FIELDS - {'id'}):
        bound = value[key]
        if bound is None:
            missing.append(f'{feature}.{key}')
        elif key == 'translation_m':
            data[key] = _vector(bound)
        else:
            data[key] = _number(bound, upper=math.pi if key == 'rotation_rad' else math.inf)
    return data


def _case(case, normal, nominal, required):
    _fields(case, {'id', 'load_source', 'response_source', 'features', 'relative_uncertainty_m'})
    sources = {'load': _label(case['load_source']), 'response': case['response_source']}
    result = {'id': _label(case['id']), 'sources': sources}
    missing = []
    if sources['response'] is None:
        missing.append('response_source')
    else:
        _label(sources['response'])
    uncertainty = case['relative_uncertainty_m']
    if uncertainty is None:
        missing.append('relative_uncertainty_m')
    else:
        uncertainty = _number(uncertainty)
    features = case['features']
    if not isinstance(features, list) or len(features) != 2:
        raise ValueError('Declare exactly two feature envelopes')
    first, second = (_feature(feature, missing) for feature in features)
    if features[0]['id'] == features[1]['id']:
        raise ValueError('Clearance requires two distinct features')
    if missing:
        return {**result, 'status': 'insufficient_data', 'missing': missing, 'lower_bound_m': None}
    relative = [b-a for a, b in zip(first['translation_m'], second['translation_m'])]
    translation = -math.hypot(*relative) if normal is None else math.fsum(v*n for v, n in zip(relative, normal))
    tilt = sum(2 * f['radius_m'] * math.sin(f['rotation_rad'] / 2) for f in (first, second))
    deductions = {'rotation_m': tilt, 'deformation_m': first['deformation_m'] + second['deformation_m'],
                  'tolerance_m': first['tolerance_m'] + second['tolerance_m'], 'uncertainty_m': uncertainty}
    lower = math.fsum([nominal, translation, *(-value for value in deductions.values())])
    return {**result, 'status': 'verified_bound' if lower >= required else 'unresolved',
            'relative_translation_m': relative, 'translation_contribution_m': translation,
            'deductions_m': deductions, 'lower_bound_m': lower}


def search(spec):
    _fields(spec, {'schema_version', 'frame', 'nominal_source', 'nominal_lower_bound_m',
                   'required_minimum_m', 'separating_normal', 'load_cases'})
    if type(spec['schema_version']) is not int or spec['schema_version'] != 1:
        raise ValueError('Unsupported functional clearance schema')
    _label(spec['frame'])
    _label(spec['nominal_source'])
    nominal = _number(spec['nominal_lower_bound_m'])
    required = _number(spec['required_minimum_m'])
    normal = spec['separating_normal']
    if normal is not None:
        normal = _vector(normal)
        if not math.isclose(math.hypot(*normal), 1., rel_tol=1e-12):
            raise ValueError('Expected a unit separation normal from the first feature to the second')
    cases = spec['load_cases']
    if not isinstance(cases, list) or not cases:
        raise ValueError('Declare at least one load case')
    results = [_case(case, normal, nominal, required) for case in cases]
    if len({row['id'] for row in results}) != len(results):
        raise ValueError('Load case identifiers must be distinct')
    pair = [feature['id'] for feature in cases[0]['features']]
    if any(pair != [feature['id'] for feature in case['features']] for case in cases):
        raise ValueError('Load cases must use the same ordered feature pair')
    states = {row['status'] for row in results}
    status = ('insufficient_data' if 'insufficient_data' in states else
              'unresolved' if 'unresolved' in states else 'verified_bound')
    return {'schema_version': 1, 'summary': {'status': status}, 'frame': spec['frame'],
            'nominal_source': spec['nominal_source'], 'features': pair, 'required_minimum_m': required,
            'load_cases': results, 'limitations': LIMITATIONS}
