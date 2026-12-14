"""Requirements-to-Machine v1 for single-output planar reciprocation."""
import json
from pathlib import Path

from .run import canonical, execute

COMPILER_FIELDS = frozenset({
    'cases', 'samples', 'max_stages', 'stage_ratios', 'radius_options_m',
    'rod_options_m', 'converters', 'geometry',
})
PHYSICAL_CHECKS = frozenset({
    'component_ratings', 'structural_strength', 'assembly_clearance', 'multiphysics',
})
LIMITATIONS = [
    'V1 covers a single centered slider-crank or yoke, optionally driven through ideal ratio stages.',
    'The analytical and independent dynamics checks use prescribed speed, ideal joints and sampled loads.',
    'STEP contains mass proxies on illustrative axial layers. It supplies geometry and mass properties, '
    'without fit, contact, hardware ratings, or physical acceptance evidence.',
]


def _stage(name, status, reason, evidence=None):
    return {'stage': name, 'status': status, 'reason': reason, 'evidence': evidence}


def _run(task, spec, folder):
    execute({'schema_version': 1, 'task': task, 'spec': spec}, folder)
    return json.loads((folder / 'result.json').read_bytes())


def _package(out, winner, step, cad_path='01-synthesis/cad'):
    parts = set(step['parts'])
    bodies = {body['id']: body for body in winner['mechanism']['bodies']}
    if len(parts) != step['solids'] or parts != bodies.keys() or parts != winner['properties'].keys():
        raise RuntimeError('STEP, graph and mass-property identities disagree')
    bom = []
    for part in step['parts']:
        props = winner['properties'][part]
        if any(props[key] != bodies[part][key] for key in ('mass_kg', 'inertia_kg_m2')):
            raise RuntimeError('Graph and geometry-derived mass properties disagree for ' + part)
        bom.append({'id': part, 'quantity': 1, **props, 'pose_planar_si': bodies[part]['pose'],
                    'material_grade': None, 'step': f'{cad_path}/{part}.step'})
    (out / 'bom.json').write_bytes(canonical(bom))
    (out / 'mechanism.json').write_bytes(canonical(winner['mechanism']))


def search(spec, out):
    """Create one auditable run with child runs using the normal execution contract."""
    out = Path(out)
    stages = []
    result = {'schema_version': 1, 'winner': None, 'candidates': [], 'stages': stages,
              'limitations': LIMITATIONS}
    status = _solve(spec, out, result)
    result['summary'] = {'status': status, 'candidates': len(result['candidates']),
                         'design_proposed': result['winner'] is not None}
    lines = ['# Requirements-to-Machine', '', f'**Outcome** `{status}`', '',
             '| Stage | Status | Reason | Evidence |', '|---|---|---|---|']
    for stage in stages:
        reason = stage['reason'].replace('|', r'\|').replace('\n', ' ')
        evidence = stage['evidence']
        link = f'[Open]({evidence})' if evidence else ''
        lines.append(f"| {stage['stage']} | `{stage['status']}` | {reason} | {link} |")
    lines += ['', '## Scope', '', *(f'- {limit}' for limit in LIMITATIONS), '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return result


def _solve(spec, out, result):
    stages = result['stages']
    fields = {'family', 'design', 'required_checks'}
    if fields - spec.keys():
        stages.append(_stage('input', 'insufficient_data', 'Missing ' + ', '.join(sorted(fields - spec.keys()))))
        return 'insufficient_data'
    if spec['family'] != 'planar_reciprocating' or spec.keys() - fields - {'chrono', 'max_independent_candidates'}:
        stages.append(_stage('input', 'unsupported', 'Unsupported family or requirement fields'))
        return 'unsupported'
    design, checks = spec['design'], spec['required_checks']
    if not isinstance(design, dict) or not isinstance(checks, list) or any(type(c) is not str for c in checks):
        stages.append(_stage('input', 'failed', 'Expected a design object and a list of check names'))
        return 'failed'
    if COMPILER_FIELDS - design.keys():
        stages.append(_stage('input', 'insufficient_data', 'Missing ' + ', '.join(sorted(COMPILER_FIELDS - design.keys()))))
        return 'insufficient_data'
    if design.keys() - COMPILER_FIELDS:
        stages.append(_stage('input', 'unsupported', 'Unknown design fields'))
        return 'unsupported'
    for case in design['cases'] if isinstance(design['cases'], list) else ():
        if isinstance(case, dict) and case.keys() - {'id', 'rpm', 'loads', 'limits'}:
            stages.append(_stage('input', 'unsupported', 'Unknown load case fields'))
            return 'unsupported'
    if isinstance(design.get('geometry'), dict):
        from .compiler import GEOMETRY_FIELDS
        missing = GEOMETRY_FIELDS - design['geometry'].keys()
        extra = design['geometry'].keys() - GEOMETRY_FIELDS
        if missing or extra:
            status = 'unsupported' if extra else 'insufficient_data'
            stages.append(_stage('input', status, 'Unexpected or missing geometry fields ' + ', '.join(sorted(extra | missing))))
            return status
    if not checks or len(checks) != len(set(checks)) or 'chrono' not in checks:
        stages.append(_stage('input', 'insufficient_data', 'Declare Chrono as a required independent check'))
        return 'insufficient_data'
    finalists = spec.get('max_independent_candidates', 1)
    if type(finalists) is not int or not 1 <= finalists <= 8:
        stages.append(_stage('input', 'failed', 'max_independent_candidates must be in 1..8'))
        return 'failed'
    stages.append(_stage('input', 'verified', 'Recognized schema and SI fields. Original request retained.', 'request.json'))
    compiler_spec = {'schema_version': 1, **design}
    if finalists > 1:
        compiler_spec['max_finalists'] = finalists
    try:
        synthesis = _run('compiled_chain', compiler_spec, out / '01-synthesis')
    except ImportError as exc:
        stages.append(_stage('synthesis', 'backend_unavailable', str(exc)))
        return 'backend_unavailable'
    except KeyError as exc:
        stages.append(_stage('synthesis', 'insufficient_data', f'Missing design field {exc}'))
        return 'insufficient_data'
    except (TypeError, ValueError) as exc:
        status = 'budget_exhausted' if str(exc) == 'Candidate budget exceeded' else 'failed'
        stages.append(_stage('synthesis', status, str(exc)))
        return status
    except RuntimeError as exc:
        stages.append(_stage('synthesis', 'numerical_failure', str(exc)))
        return 'numerical_failure'
    winner = synthesis['winner']
    result.update(winner=winner, candidates=synthesis['candidates'], backend=synthesis['backend'])
    if winner is None:
        unresolved = any(any(f in {'compile_or_solve', 'graph_solve'}
                             for f in row['failures'] + row.get('refinement', {}).get('failures', []))
                         for row in synthesis['candidates'])
        status = 'numerical_failure' if unresolved else 'infeasible'
        stages.append(_stage('synthesis', status, 'No candidate passed the refined native gates.', '01-synthesis/result.json'))
        return status
    stages.append(_stage('synthesis', 'verified', 'Bounded enumeration, mass ranking and refined native checks passed.',
                         '01-synthesis/result.json'))
    winner, comparisons, attempt, folder = _select_for_package(spec, out, synthesis, result)
    result['winner'] = winner
    cad_path = '01-synthesis/cad' if attempt == 1 else f'{folder}/cad'
    step = synthesis['step']
    try:
        if attempt != 1:
            from .compiler import export_winner
            step = export_winner({**synthesis, 'winner': winner}, out / cad_path)
        _package(out, winner, step, cad_path)
    except RuntimeError as exc:
        stages.append(_stage('package', 'numerical_failure', str(exc)))
        stages.extend(comparisons)
        return 'numerical_failure'
    stages.append(_stage('package', 'verified', 'STEP re-import and BOM-to-graph identity and mass checks passed.',
                         'bom.json'))
    stages.extend(comparisons)
    tried = len(result.get('independent_attempts', []))
    if tried > 1:
        passed = all(s['status'] == 'verified' for s in comparisons)
        stages.append(_stage('redesign', 'verified' if passed else 'verification_pending',
                             f'Independent checks considered {tried} ranked candidates.', 'result.json'))
    for check in sorted(set(checks) - {'chrono'}):
        reason = ('Requires physical assembly, component, or load-path data beyond this family.'
                  if check in PHYSICAL_CHECKS else f'Unknown check {check}')
        stages.append(_stage('physical_check', 'unsupported', reason))
    outcomes = {stage['status'] for stage in stages}
    for status in ('failed', 'numerical_failure', 'backend_unavailable', 'budget_exhausted',
                   'insufficient_data', 'unsupported'):
        if status in outcomes:
            return status
    return 'verified' if outcomes == {'verified'} else 'verification_pending'


def _select_for_package(spec, out, synthesis, result):
    design = spec['design']
    candidates = synthesis.get('finalists', [synthesis['winner']])
    attempts = []
    for attempt, candidate in enumerate(candidates, start=1):
        folder = '' if attempt == 1 else f'candidate-{attempt:02d}'
        comparisons = [_chrono(spec.get('chrono'), design['samples'], candidate, case, index, out, folder)
                       for index, case in enumerate(design['cases'], start=1)]
        attempts.append({'rank': attempt, 'candidate': {k: candidate[k] for k in
                         ('radius_m', 'rod_m', 'converter', 'stage_ratios') if k in candidate},
                         'checks': comparisons})
        retryable = all(s['status'] in ('verified', 'numerical_failure') or s['reason'] == 'comparison_failed'
                        for s in comparisons)
        if all(s['status'] == 'verified' for s in comparisons) or not retryable:
            break
    if 'finalists' in synthesis:
        result['independent_attempts'] = attempts
    if all(s['status'] == 'verified' for s in comparisons):
        return candidate, comparisons, attempt, folder
    if not retryable:
        return candidate, comparisons, attempt, folder
    return candidates[0], attempts[0]['checks'], 1, ''


def _chrono(config, samples, winner, case, index, out, prefix=''):
    name = f'chrono_case_{index}'
    if config is None:
        return _stage(name, 'insufficient_data', 'Chrono solver settings and tolerances are required.')
    if not isinstance(config, dict) or config.keys() != {'chrono', 'tolerances', 'timeout_s'}:
        return _stage(name, 'failed', 'Invalid Chrono configuration fields.')
    folder = (Path(prefix) / f'{index + 1:02d}-chrono').as_posix()
    try:
        comparison = _run('chrono_dynamics', {
            **config, 'mode': 'prescribed_speed', 'rpm': case['rpm'],
            'samples': 2 * samples * winner['output_cycles'],
            'mechanism': {**winner['mechanism'], 'loads': case['loads']},
        }, out / folder)
    except (KeyError, TypeError, ValueError) as exc:
        return _stage(name, 'failed', str(exc))
    except (RuntimeError, ArithmeticError) as exc:
        return _stage(name, 'numerical_failure', str(exc))
    raw = comparison['summary']['status']
    status = {'comparison_passed': 'verified', 'comparison_failed': 'failed',
              'backend_unavailable': 'backend_unavailable', 'backend_timeout': 'budget_exhausted'}.get(
                  raw, 'numerical_failure')
    return _stage(name, status, raw, f'{folder}/result.json')
