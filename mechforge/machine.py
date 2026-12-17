"""Requirements-to-Machine v1 for single-output planar reciprocation."""
import json
import math
from pathlib import Path

from .run import canonical, execute

COMPILER_FIELDS = frozenset({
    'cases', 'samples', 'max_stages', 'stage_ratios', 'radius_options_m',
    'rod_options_m', 'converters', 'geometry',
})
PHYSICAL_CHECKS = frozenset({
    'component_ratings', 'structural_strength', 'assembly_clearance', 'multiphysics',
})
TYPED_FIELDS = frozenset({'requirement', 'grammar', 'material', 'samples_per_output_cycle',
                          'verify_tolerances'})
LIMITATIONS = [
    'V1 covers a single centered slider-crank or yoke, optionally driven through ideal ratio stages.',
    'The analytical and independent dynamics checks use prescribed speed, ideal joints and sampled loads.',
    'STEP contains mass proxies on illustrative axial layers. It supplies geometry and mass properties, '
    'without fit, contact, hardware ratings, or physical acceptance evidence.',
]
TYPED_LIMITATIONS = [
    'Typed planar synthesis supports rotary outputs, slotted yokes, sliders and three-link rockers.',
    'One prescribed-speed case, ideal joints and sampled dynamics. Chrono compares the existing planar graph.',
    'STEP represents homogeneous mass proxies on separate axial layers. Hardware, fits, contact and strength require further evidence.',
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
        if any(not math.isclose(props[key], bodies[part][key], rel_tol=1e-8)
               for key in ('mass_kg', 'inertia_kg_m2')):
            raise RuntimeError('Graph and geometry-derived mass properties disagree for ' + part)
        if props.get('material') != bodies[part].get('material'):
            raise RuntimeError('Graph and CAD material declarations disagree for ' + part)
        if props.get('spindle') != bodies[part].get('spindle'):
            raise RuntimeError('Graph and CAD spindle declarations disagree for ' + part)
        filename = step.get('part_files', {}).get(part, part + '.step')
        bom.append({'id': part, 'quantity': 1, **props, 'pose_planar_si': bodies[part]['pose'],
                    'material_grade': None, 'step': f'{cad_path}/{filename}'})
    (out / 'bom.json').write_bytes(canonical(bom))
    (out / 'mechanism.json').write_bytes(canonical(winner['mechanism']))


def search(spec, out):
    """Create one auditable run with child runs using the normal execution contract."""
    out = Path(out)
    stages = []
    limitations = TYPED_LIMITATIONS if spec.get('family') == 'typed_planar' else LIMITATIONS
    result = {'schema_version': 1, 'winner': None, 'candidates': [], 'stages': stages,
              'limitations': limitations}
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
    lines += ['', '## Scope', '', *(f'- {limit}' for limit in limitations), '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return result


def _solve(spec, out, result):
    stages = result['stages']
    fields = {'family', 'design', 'required_checks'}
    if fields - spec.keys():
        stages.append(_stage('input', 'insufficient_data', 'Missing ' + ', '.join(sorted(fields - spec.keys()))))
        return 'insufficient_data'
    typed = spec['family'] == 'typed_planar'
    extras = {'chrono', 'max_independent_candidates', 'max_complete_candidates', 'load_balance', 'link_structure', 'linear_guides',
              'support_layout', 'support_response', 'assembly_clearance', 'detailed_dynamics', 'pin_strength'}
    if (not typed and spec['family'] != 'planar_reciprocating') or spec.keys() - fields - extras:
        stages.append(_stage('input', 'unsupported', 'Unsupported family or requirement fields'))
        return 'unsupported'
    design, checks = spec['design'], spec['required_checks']
    if not isinstance(design, dict) or not isinstance(checks, list) or any(type(c) is not str for c in checks):
        stages.append(_stage('input', 'failed', 'Expected a design object and a list of check names'))
        return 'failed'
    expected = TYPED_FIELDS if typed else COMPILER_FIELDS
    if expected - design.keys():
        stages.append(_stage('input', 'insufficient_data', 'Missing ' + ', '.join(sorted(expected - design.keys()))))
        return 'insufficient_data'
    if design.keys() - expected - ({'max_candidates', 'component_materials', 'rotary_supports'} if typed else set()):
        stages.append(_stage('input', 'unsupported', 'Unknown design fields'))
        return 'unsupported'
    declared_cases = design.get('cases')
    for case in declared_cases if isinstance(declared_cases, list) else ():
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
    if 'load_transfer' in checks:
        from .planar_loads import validate_tolerances
        if 'load_balance' not in spec:
            stages.append(_stage('input', 'insufficient_data', 'Load transfer requires force and moment tolerances'))
            return 'insufficient_data'
        try:
            validate_tolerances(spec['load_balance'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'load_balance' in spec:
        stages.append(_stage('input', 'unsupported', 'load_balance requires the load_transfer check'))
        return 'unsupported'
    if 'link_fem' in checks:
        from .link_fem import validate_config
        if not typed:
            stages.append(_stage('input', 'unsupported', 'link_fem requires a typed rectangular rod'))
            return 'unsupported'
        if 'link_structure' not in spec or 'load_transfer' not in checks:
            stages.append(_stage('input', 'insufficient_data', 'link_fem requires link_structure and load_transfer'))
            return 'insufficient_data'
        try:
            validate_config(spec['link_structure'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'link_structure' in spec:
        stages.append(_stage('input', 'unsupported', 'link_structure requires the link_fem check'))
        return 'unsupported'
    if 'linear_guides' in checks:
        from .linear_guide import validate_config
        if not typed:
            stages.append(_stage('input', 'unsupported', 'Linear guides require typed planar outputs'))
            return 'unsupported'
        if 'linear_guides' not in spec or 'load_transfer' not in checks:
            stages.append(_stage('input', 'insufficient_data', 'Linear guides require a guide configuration and load transfer'))
            return 'insufficient_data'
        try:
            validate_config(spec['linear_guides'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'linear_guides' in spec:
        stages.append(_stage('input', 'unsupported', 'Guide configuration requires the linear_guides check'))
        return 'unsupported'
    if 'rotary_supports' in checks:
        from .rotary_support import validate_profiles
        if not typed:
            stages.append(_stage('input', 'unsupported', 'Rotary supports require typed planar rotary components'))
            return 'unsupported'
        if 'rotary_supports' not in design or 'load_transfer' not in checks:
            stages.append(_stage('input', 'insufficient_data', 'Rotary supports require profiles and load transfer'))
            return 'insufficient_data'
        try:
            validate_profiles(design['rotary_supports'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'rotary_supports' in design:
        stages.append(_stage('input', 'unsupported', 'Spindle profiles require the rotary_supports check'))
        return 'unsupported'
    if 'support_layout' in checks:
        from .support_layout import LayoutBudgetError, validate_config
        if 'support_layout' not in spec or not {'linear_guides', 'rotary_supports'}.intersection(checks):
            stages.append(_stage('input', 'insufficient_data', 'Support layout requires declared materialized support groups'))
            return 'insufficient_data'
        try:
            validate_config(spec['support_layout'])
        except LayoutBudgetError as exc:
            stages.append(_stage('input', 'budget_exhausted', str(exc)))
            return 'budget_exhausted'
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'support_layout' in spec:
        stages.append(_stage('input', 'unsupported', 'Axial placements require the support_layout check'))
        return 'unsupported'
    if 'support_response' in checks:
        from .support_response import validate_config
        if 'support_response' not in spec or not {'linear_guides', 'rotary_supports'}.intersection(checks):
            stages.append(_stage('input', 'insufficient_data', 'Response requires declared models and materialized supports'))
            return 'insufficient_data'
        try:
            validate_config(spec['support_response'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'support_response' in spec:
        stages.append(_stage('input', 'unsupported', 'Support stiffness data require the support_response check'))
        return 'unsupported'
    if typed and 'assembly_clearance' in checks:
        from .assembly_clearance import validate_config
        if 'assembly_clearance' not in spec or not {'support_layout', 'support_response'} <= set(checks):
            stages.append(_stage('input', 'insufficient_data', 'Assembly clearance requires layout, response and body bounds'))
            return 'insufficient_data'
        try:
            validate_config(spec['assembly_clearance'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'assembly_clearance' in spec:
        stages.append(_stage('input', 'unsupported', 'Whole-package clearance requires a typed machine and a mandatory check'))
        return 'unsupported'
    if 'detailed_dynamics' in checks:
        from .detailed_dynamics import validate_config
        joints = spec.get('assembly_clearance', {})
        if ('detailed_dynamics' not in spec or 'assembly_clearance' not in checks
                or not (joints.get('pin_joints') or joints.get('slot_pins'))):
            stages.append(_stage('input', 'insufficient_data', 'Detailed dynamics requires materialized pins and their material'))
            return 'insufficient_data'
        if 'link_fem' in checks:
            stages.append(_stage('input', 'unsupported', 'The rectangular rod FEM check requires an unmodified rod'))
            return 'unsupported'
        try:
            validate_config(spec['detailed_dynamics'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'detailed_dynamics' in spec:
        stages.append(_stage('input', 'unsupported', 'Detailed pin material requires the detailed_dynamics check'))
        return 'unsupported'
    if 'pin_strength' in checks:
        from .pin_strength import validate_config
        if ('pin_strength' not in spec or 'detailed_dynamics' not in checks
                or not spec.get('assembly_clearance', {}).get('pin_joints')):
            stages.append(_stage('input', 'insufficient_data', 'Pin strength requires detailed dynamics and sourced limits'))
            return 'insufficient_data'
        try:
            validate_config(spec['pin_strength'])
        except ValueError as exc:
            stages.append(_stage('input', 'failed', str(exc)))
            return 'failed'
    elif 'pin_strength' in spec:
        stages.append(_stage('input', 'unsupported', 'Pin limits require the pin_strength check'))
        return 'unsupported'
    finalists = spec.get('max_independent_candidates', 1)
    if type(finalists) is not int or not 1 <= finalists <= 8:
        stages.append(_stage('input', 'failed', 'max_independent_candidates must be in 1..8'))
        return 'failed'
    complete = spec.get('max_complete_candidates')
    if 'max_complete_candidates' in spec:
        if not typed or 'max_independent_candidates' in spec:
            stages.append(_stage('input', 'unsupported', 'Complete candidate checks require their own typed shortlist'))
            return 'unsupported'
        if type(complete) is not int or not 1 <= complete <= 8:
            stages.append(_stage('input', 'failed', 'max_complete_candidates must be in 1..8'))
            return 'failed'
        finalists = complete
    stages.append(_stage('input', 'verified', 'Recognized schema and SI fields. Original request retained.', 'request.json'))
    compiler_spec = {'schema_version': 1, **design}
    requirement = design.get('requirement')
    outputs = requirement.get('outputs') if isinstance(requirement, dict) else None
    if typed and isinstance(outputs, list) and any(isinstance(output, dict) and
                                                   output.get('kind') == 'linear_reciprocating' for output in outputs):
        compiler_spec['physical_topology'] = {
            'rod_bodies': [spec['link_structure']['body']] if 'link_fem' in checks else [],
            'revolute_pairs': [[pin['a'], pin['b']]
                               for pin in spec.get('assembly_clearance', {}).get('pin_joints', [])],
            'slot_pairs': [[pin['yoke'], pin['crank']]
                           for pin in spec.get('assembly_clearance', {}).get('slot_pins', [])],
        }
    if finalists > 1:
        compiler_spec['max_finalists'] = finalists
    try:
        synthesis = _run('typed_synthesis' if typed else 'compiled_chain', compiler_spec, out / '01-synthesis')
    except ImportError as exc:
        stages.append(_stage('synthesis', 'backend_unavailable', str(exc)))
        return 'backend_unavailable'
    except NotImplementedError as exc:
        stages.append(_stage('synthesis', 'unsupported', str(exc)))
        return 'unsupported'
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
        unresolved = any(any(f in {'compile_or_solve', 'graph_solve', 'verification_solve'}
                             for f in row['failures'] + row.get('refinement', {}).get('failures', [])
                             + row.get('verification', {}).get('failures', []))
                         for row in synthesis['candidates'])
        status = 'numerical_failure' if unresolved else 'infeasible'
        if not unresolved:
            blockers = {f for row in synthesis['candidates'] for f in row['failures']}
            status = next((s for s in ('insufficient_data', 'unsupported', 'budget_exhausted')
                           if s in blockers), status)
        stages.append(_stage('synthesis', status, 'No candidate passed the refined native gates.', '01-synthesis/result.json'))
        return status
    stages.append(_stage('synthesis', 'verified', 'Bounded enumeration, mass ranking and refined native checks passed.',
                         '01-synthesis/result.json'))
    if complete is not None:
        return _verify_shortlist(spec, out, synthesis, result)
    winner, comparisons, attempt, folder = _select_for_package(spec, out, synthesis, result)
    cad_path = ('cad' if typed else '01-synthesis/cad') if attempt == 1 else f'{folder}/cad'
    return _verify_candidate(spec, out, synthesis, result, winner, comparisons, cad_path)


def _verify_shortlist(spec, out, synthesis, result):
    """Keep each complete attempt isolated and expose the selected bundle."""
    attempts = []
    selected = None
    for rank, candidate in enumerate(synthesis['finalists'], 1):
        prefix = f'complete-attempts/candidate-{rank:02d}'
        folder = out/prefix
        folder.mkdir(parents=True)
        local = {'schema_version': 1, 'stages': [], 'backend': dict(synthesis['backend'])}
        comparison = _chrono(spec.get('chrono'), candidate['samples'], candidate, candidate['case'], 1, folder)
        status = _verify_candidate(spec, folder, synthesis, local, candidate, [comparison], 'cad')
        local['summary'] = {'status': status}
        (folder/'result.json').write_bytes(canonical(local))
        attempts.append({'rank': rank, 'status': status, 'evidence': f'{prefix}/result.json'})
        record = (local, prefix, rank)
        if selected is None:
            selected = record
        if status == 'verified' or status == 'backend_unavailable':
            selected = record
            break
    local, prefix, rank = selected
    result['complete_attempts'] = attempts
    accepted = local['summary']['status'] == 'verified'
    result['selected_candidate_rank'] = rank if accepted else None
    result['winner'] = local['winner'] if accepted else None
    result['selected_bundle' if accepted else 'diagnostic_bundle'] = prefix
    result['backend'] = local['backend']
    if accepted and 'package' in local:
        result['package'] = {key: f'{prefix}/{value}' if isinstance(value, str) else value
                             for key, value in local['package'].items()}
    for key in ('linear_guides', 'rotary_supports', 'support_layout', 'support_response',
                'assembly_clearance', 'link_fem', 'detailed_dynamics', 'pin_strength'):
        if accepted and key in local:
            result[key] = {**local[key], 'result': f'{prefix}/{local[key]["result"]}'}
    for stage in local['stages']:
        evidence = stage['evidence']
        result['stages'].append({**stage, 'evidence': f'{prefix}/{evidence}' if evidence else None})
    statuses = {attempt['status'] for attempt in attempts}
    status = local['summary']['status']
    if status != 'verified':
        if 'backend_unavailable' in statuses:
            status = 'backend_unavailable'
        elif synthesis['summary']['verified'] > len(attempts):
            status = 'budget_exhausted'
        else:
            status = next((state for state in ('verification_pending', 'numerical_failure', 'insufficient_data',
                                               'unsupported', 'budget_exhausted') if state in statuses), 'failed')
    result['stages'].append(_stage('complete_search', status,
                                   f'Complete checks tried {len(attempts)} ranked candidates.', f'{prefix}/result.json'))
    return status


def _verify_candidate(spec, out, synthesis, result, winner, comparisons, cad_path):
    stages = result['stages']
    typed = spec['family'] == 'typed_planar'
    checks = spec['required_checks']
    result['winner'] = winner
    try:
        if typed:
            from .typed_cad import export_winner
            step = export_winner({**synthesis, 'winner': winner}, out / cad_path)
        elif cad_path != '01-synthesis/cad':
            from .compiler import export_winner
            step = export_winner({**synthesis, 'winner': winner}, out / cad_path)
        else:
            step = synthesis['step']
        _package(out, winner, step, cad_path)
        if 'cadquery' in step:
            result['backend']['cadquery'] = step['cadquery']
        result['package'] = {'assembly_step': f'{cad_path}/assembly.step',
                             'mass_properties': step.get('step_properties'),
                             'bom': 'bom.json', 'mechanism': 'mechanism.json'}
    except ImportError as exc:
        stages.append(_stage('package', 'backend_unavailable', str(exc)))
        stages.extend(comparisons)
        return 'backend_unavailable'
    except RuntimeError as exc:
        stages.append(_stage('package', 'numerical_failure', str(exc)))
        stages.extend(comparisons)
        return 'numerical_failure'
    stages.append(_stage('package', 'verified', 'STEP re-import and BOM-to-graph identity and mass checks passed.',
                         'bom.json'))
    stages.extend(comparisons)
    if 'load_transfer' in checks:
        transfer = _load_transfer(out, winner, comparisons, spec['load_balance'])
        stages.append(transfer)
        if 'link_fem' in checks:
            stages.append(_link_fem(out, spec, result, transfer))
        support_stages = []
        if 'linear_guides' in checks:
            support_stages.append(_linear_guides(out, spec, result, transfer))
        if 'rotary_supports' in checks:
            support_stages.append(_rotary_supports(out, spec, result, transfer))
        stages.extend(support_stages)
        placement = []
        if 'support_layout' in checks:
            placement.append(_support_layout(out, spec, result, support_stages))
        if 'support_response' in checks:
            from .support_response import analyze
            placement.append(_support_analysis('support_response', analyze, out, spec['support_response'],
                                               result, support_stages))
        stages.extend(placement)
        if typed and 'assembly_clearance' in checks:
            from functools import partial
            from .assembly_clearance import analyze as analyze_assembly
            clearance_stage = _support_analysis('assembly_clearance', partial(analyze_assembly, winner=winner),
                                                out, spec['assembly_clearance'], result, placement)
            stages.append(clearance_stage)
            if 'detailed_dynamics' in checks:
                from .detailed_dynamics import analyze as replay
                response = next(stage for stage in placement if stage['stage'] == 'support_response')
                detailed_stage = _support_analysis('detailed_dynamics', partial(replay, winner=winner),
                                                   out, spec, result, [clearance_stage, response])
                stages.append(detailed_stage)
                if 'pin_strength' in checks:
                    from .pin_strength import analyze as check_pins
                    stages.append(_support_analysis('pin_strength', check_pins, out, spec, result,
                                                    [clearance_stage, detailed_stage]))
    tried = len(result.get('independent_attempts', []))
    if tried > 1:
        passed = all(s['status'] == 'verified' for s in comparisons)
        stages.append(_stage('redesign', 'verified' if passed else 'verification_pending',
                             f'Independent checks considered {tried} ranked candidates.', 'result.json'))
    implemented = {'chrono', 'load_transfer', 'link_fem', 'linear_guides', 'rotary_supports',
                   'support_layout', 'support_response', 'detailed_dynamics', 'pin_strength'}
    if typed:
        implemented.add('assembly_clearance')
    for check in sorted(set(checks) - implemented):
        reason = ('Requires physical assembly, component, or load-path data beyond this family.'
                  if check in PHYSICAL_CHECKS else f'Unknown check {check}')
        stages.append(_stage('physical_check', 'unsupported', reason))
    outcomes = {stage['status'] for stage in stages}
    for status in ('failed', 'numerical_failure', 'backend_unavailable', 'budget_exhausted',
                   'insufficient_data', 'unsupported'):
        if status in outcomes:
            return status
    return 'verified' if outcomes == {'verified'} else 'verification_pending'


def _support_analysis(name, analyze, out, config, result, prerequisites):
    if not prerequisites or any(stage['status'] != 'verified' for stage in prerequisites):
        return _stage(name, 'verification_pending', 'Required preceding checks have not passed.')
    try:
        status, path = analyze(out, config, prerequisites)
    except ImportError as exc:
        return _stage(name, 'backend_unavailable', str(exc))
    except (ValueError, KeyError, TypeError) as exc:
        return _stage(name, 'failed', str(exc))
    except (RuntimeError, ArithmeticError) as exc:
        return _stage(name, 'numerical_failure', str(exc))
    result[name] = {'result': path}
    reason = {'verified': 'Required checks meet their declared limits.',
              'failed': 'A declared model limit is contradicted by the evidence.',
              'verification_pending': 'The model did not establish all requested bounds.'}.get(status, status)
    return _stage(name, status, reason, path)


def _linear_guides(out, spec, result, transfer):
    from .linear_guide import analyze

    if transfer['status'] != 'verified':
        return _stage('linear_guides', 'verification_pending', 'Required load transfer has not passed.')
    try:
        status, path = analyze(out, result['winner'], spec['linear_guides'], transfer['evidence'], spec['load_balance'])
    except ImportError as exc:
        return _stage('linear_guides', 'backend_unavailable', str(exc))
    except (ValueError, KeyError, TypeError) as exc:
        return _stage('linear_guides', 'failed', str(exc))
    except RuntimeError as exc:
        return _stage('linear_guides', 'numerical_failure', str(exc))
    result['linear_guides'] = {'result': path}
    reason = ('Nominal guide gap and sampled ideal rail resultants verified.'
              if status == 'verified' else 'A mandatory guide geometry check failed.')
    return _stage('linear_guides', status, reason, path)


def _rotary_supports(out, spec, result, transfer):
    from .rotary_support import analyze

    if transfer['status'] != 'verified':
        return _stage('rotary_supports', 'verification_pending', 'Required load transfer has not passed.')
    try:
        status, path = analyze(out, result['winner'], spec['design']['rotary_supports'], transfer['evidence'],
                               spec['load_balance'])
    except ImportError as exc:
        return _stage('rotary_supports', 'backend_unavailable', str(exc))
    except (ValueError, KeyError, TypeError) as exc:
        return _stage('rotary_supports', 'failed', str(exc))
    except RuntimeError as exc:
        return _stage('rotary_supports', 'numerical_failure', str(exc))
    result['rotary_supports'] = {'result': path}
    reason = ('Nominal spindle fit and sampled sleeve resultants verified.'
              if status == 'verified' else 'A mandatory spindle support geometry check failed.')
    return _stage('rotary_supports', status, reason, path)


def _support_layout(out, spec, result, support_stages):
    from .support_layout import analyze

    if not support_stages or any(stage['status'] != 'verified' for stage in support_stages):
        return _stage('support_layout', 'verification_pending', 'Required support groups have not passed.')
    try:
        status, path = analyze(out, spec['support_layout'], support_stages)
    except ImportError as exc:
        return _stage('support_layout', 'backend_unavailable', str(exc))
    except (ValueError, KeyError, TypeError) as exc:
        return _stage('support_layout', 'failed', str(exc))
    except RuntimeError as exc:
        return _stage('support_layout', 'numerical_failure', str(exc))
    result['support_layout'] = {'result': path}
    reason = {'verified': 'Support groups remain separated over nominal travel.',
              'failed': 'A measured assembled-pose distance violates the minimum.',
              'verification_pending': 'A swept envelope could not establish the required separation.'}[status]
    return _stage('support_layout', status, reason, path)


def _link_fem(out, spec, result, transfer_stage):
    from .link_fem import analyze_machine

    if transfer_stage['status'] != 'verified':
        return _stage('link_fem', 'verification_pending', 'Required load transfer has not passed.')
    try:
        structural = analyze_machine(spec['link_structure'], out, spec, result)
    except (ValueError, KeyError, TypeError) as exc:
        return _stage('link_fem', 'failed', str(exc))
    path = 'link-fem/result.json'
    (out / path).write_bytes(canonical(structural))
    result['link_fem'] = {'body': spec['link_structure']['body'], 'result': path,
                          'backend': structural['backend']}
    raw = structural['summary']['status']
    status = {'checks_passed': 'verified', 'checks_failed': 'failed', 'backend_unavailable': 'backend_unavailable',
              'backend_cad_unavailable': 'backend_unavailable', 'backend_timeout': 'budget_exhausted'}.get(
                  raw, 'numerical_failure')
    return _stage('link_fem', status, raw, path)


def _load_transfer(out, winner, comparisons, limits, *, path='load-transfer.json'):
    from .planar_loads import transfer

    if any(s['status'] != 'verified' for s in comparisons):
        return _stage('load_transfer', 'verification_pending', 'Required dynamics comparison has not passed.')
    cases = []
    try:
        for stage in comparisons:
            comparison = out / stage['evidence']
            request = json.loads((comparison.parent / 'request.json').read_bytes())['spec']
            result = json.loads(comparison.read_bytes())
            graph = request['mechanism']
            if graph != {**winner['mechanism'], 'loads': graph['loads']}:
                raise ValueError('Dynamics graph does not match the packaged candidate')
            report = transfer(graph, result['reference']['rows'], limits)
            cases.append({**report, 'rpm': request['rpm'], 'source': stage['evidence']})
    except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
        return _stage('load_transfer', 'numerical_failure', str(exc))
    (out / path).write_bytes(canonical({'schema_version': 1, 'cases': cases}))
    if all(case['status'] == 'verified' for case in cases):
        return _stage('load_transfer', 'verified', 'Every sampled body satisfies the declared Newton–Euler residual limits.', path)
    return _stage('load_transfer', 'failed', 'Body force or moment balance exceeds the declared limit.', path)


def _select_for_package(spec, out, synthesis, result):
    design = spec['design']
    candidates = synthesis.get('finalists', [synthesis['winner']])
    attempts = []
    for attempt, candidate in enumerate(candidates, start=1):
        folder = '' if attempt == 1 else f'candidate-{attempt:02d}'
        if spec['family'] == 'typed_planar':
            cases = [candidate['case']]
            samples = candidate['samples']
        else:
            cases = design['cases']
            samples = 2 * design['samples'] * candidate['output_cycles']
        comparisons = [_chrono(spec.get('chrono'), samples, candidate, case, index, out, folder)
                       for index, case in enumerate(cases, start=1)]
        attempts.append({'rank': attempt, 'candidate': {k: candidate[k] for k in
                         ('radius_m', 'rod_m', 'converter', 'stage_ratios', 'chains', 'dims') if k in candidate},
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
            'samples': samples,
            **({'horizon': winner['horizon']} if 'horizon' in winner else {}),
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
