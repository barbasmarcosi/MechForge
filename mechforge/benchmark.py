"""Execute and score independently supplied cases under benchmark protocol v1."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import time

from .run import canonical, digest, execute, verify
from .process_memory import ProcessMemory

ROOT = Path(__file__).resolve().parents[1]


def _git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def _frozen(path):
    committed = _git('show', 'HEAD:' + path.relative_to(ROOT).as_posix())
    local = path.read_bytes().replace(b'\r\n', b'\n')
    if local != committed.replace(b'\r\n', b'\n'):
        raise ValueError(f'{path.name} differs from the committed input')
    return local


def _criterion(criterion, result):
    kind = criterion['kind']
    if kind in ('unsupported', 'insufficient_data'):
        return kind, criterion['reason']
    if kind == 'stage':
        stage = next((s for s in result.get('stages', []) if s['stage'] == criterion['stage']), None)
        return (stage['status'], stage['evidence']) if stage else ('verification_pending', None)
    if kind != 'metric':
        raise ValueError('Unknown criterion kind ' + kind)
    cases = (result.get('winner') or {}).get('cases', [])
    case = next((r for r in cases if r['id'] == criterion['case']), {})
    metrics = case.get('metrics', {})
    if 'output' in criterion:
        metrics = metrics.get('outputs', {}).get(criterion['output'], {})
    measurement = metrics.get(criterion['metric'])
    if measurement is None:
        return 'verification_pending', None
    limits = criterion['bounds']
    passed = limits.get('min', -math.inf) <= measurement <= limits.get('max', math.inf)
    return ('verified' if passed else 'failed'), measurement


def _check_definition(record):
    if (record.get('protocol_version') != 1 or record.get('split') not in {'development', 'held_out'}
            or not all(isinstance(record.get(k), str) and record[k].strip()
                       for k in ('architecture', 'selected_by', 'human_interventions'))):
        raise ValueError('Require protocol v1, split, architecture, independent selector and human interventions')
    criteria = record['criteria']
    if not criteria or len({c['id'] for c in criteria}) != len(criteria):
        raise ValueError('Require distinct criteria')
    for c in criteria:
        if type(c['hard']) is not bool:
            raise ValueError('Each criterion must declare whether it is hard')
        kind = c['kind']
        if kind in ('unsupported', 'insufficient_data') and c.get('reason'):
            continue
        if kind == 'stage' and c.get('stage'):
            continue
        if kind == 'metric' and c.get('case') and c.get('metric'):
            if 'output' in c and (not isinstance(c['output'], str) or not c['output']):
                raise ValueError('Invalid output for criterion ' + c['id'])
            b = c['bounds']
            if (b and b.keys() <= {'min', 'max'} and all(type(v) in (int, float) and math.isfinite(v) for v in b.values())
                    and b.get('min', -math.inf) <= b.get('max', math.inf)):
                continue
        raise ValueError('Invalid criterion ' + c['id'])


def run(case):
    case = Path(case).resolve()
    if case.parent != ROOT / 'benchmarks' or not re.fullmatch('[a-z0-9][a-z0-9-]*', case.name):
        raise ValueError('Expected benchmarks/<id>')
    source = _frozen(case / 'SOURCE.md')
    definition = _frozen(case / 'criteria.json')
    encoded = _frozen(case / 'request.json')
    record = json.loads(definition)
    _check_definition(record)
    if (_git('diff', 'HEAD', '--name-only', '--', 'mechforge') or
            _git('ls-files', '--others', '--exclude-standard', '--', 'mechforge')):
        raise ValueError('Execute the committed implementation')
    request = json.loads(encoded)
    if request.get('task') != 'requirements_to_machine':
        raise ValueError('Protocol runner requires a requirements_to_machine request')

    attempt = {'case': case.name, 'commit': _git('rev-parse', 'HEAD').decode().strip(),
               'source_sha256': digest(source), 'criteria_sha256': digest(definition),
               'request_sha256': digest(encoded), 'split': record['split'],
               'architecture': record['architecture']}
    # Exclusive creation reserves the one allowed execution and survives interruption.
    with (case / 'attempt.json').open('xb') as file:
        file.write(canonical(attempt))
    start = time.perf_counter()
    manifest = {}
    result = {}
    integrity = None
    error = None
    with ProcessMemory() as memory:
        try:
            manifest = execute(request, case / 'run')
            integrity = verify(case / 'run')
            result = json.loads((case / 'run' / 'result.json').read_bytes())
        except (OSError, ValueError, KeyError, TypeError, ImportError, RuntimeError) as exc:
            error = f'{type(exc).__name__}: {exc}'
    rows = []
    for criterion in record['criteria']:
        status, observed = _criterion(criterion, result)
        rows.append({**criterion, 'status': status, 'observed': observed})
    summary = {
        **attempt, 'status': manifest.get('status', 'verification_pending'), 'artifact_integrity': integrity,
        'error': error, 'verified': bool(integrity and integrity['valid'] and manifest.get('status') == 'verified'
                                       and all(c['status'] == 'verified' for c in rows)),
        'coverage': {'evaluated': sum(c['status'] in ('verified', 'failed') for c in rows), 'total': len(rows)},
        'hard_violations': sum(c['hard'] and c['status'] == 'failed' for c in rows),
        'wall_s': time.perf_counter() - start, 'peak_memory_bytes': memory.peak_bytes,
        'memory_measurement': memory.report(),
        'peak_memory_reason': None if memory.peak_bytes is not None else 'No resident memory sample available',
        'candidate_count': len(result.get('candidates', [])),
        'candidate_rejections': sum(bool(c.get('failures') or c.get('refinement', {}).get('failures'))
                                    for c in result.get('candidates', [])),
        'backend': manifest.get('backend', {}), 'human_interventions': record['human_interventions'],
        'criteria': rows, 'winner_metrics': (result.get('winner') or {}).get('cases'),
        'independent_checks': [s for s in result.get('stages', []) if s['stage'].startswith('chrono_case_')],
        'reproducibility': 'Input hashes and artifact integrity recorded. Held-out executions are single-attempt.',
    }
    (case / 'score.json').write_bytes(canonical(summary))
    lines = [f'# Benchmark {case.name}', '', f"Outcome `{summary['status']}`",
             f"Fully verified `{summary['verified']}`", '', '[Score](score.json) · [Attempt](attempt.json)']
    if manifest:
        lines.append('[Run manifest](run/manifest.json) · [Engineering report](run/report.md)')
    (case / 'RESULT.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return summary


def compare(paths):
    scores = [json.loads((Path(path) / 'score.json').read_bytes()) for path in paths]
    held_out = sum(r['split'] == 'held_out' for r in scores)
    distinct = len({r['architecture'] for r in scores}) == len({r['case'] for r in scores}) == 5
    return {'protocol_v1_complete': len(scores) == 5 and held_out >= 3 and distinct,
            'held_out_count': held_out,
            'cases': [{**{k: r[k] for k in ('case', 'architecture', 'split', 'verified', 'coverage',
                                            'hard_violations', 'wall_s', 'candidate_count')},
                       'peak_memory_bytes': r.get('peak_memory_bytes'),
                       'memory_measurement': r.get('memory_measurement')} for r in scores]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('run').add_argument('case', type=Path)
    commands.add_parser('compare').add_argument('cases', type=Path, nargs='+')
    args = parser.parse_args()
    if args.command == 'run':
        summary = run(args.case)
    else:
        summary = compare(args.cases)
    print(canonical(summary).decode(), end='')


if __name__ == '__main__':
    main()
