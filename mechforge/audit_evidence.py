"""Check every standard run manifest in an evidence tree without running solvers."""
import argparse
from pathlib import Path

from .run import canonical, verify


def audit(root: Path) -> dict:
    failures = {}
    runs = 0
    for manifest in sorted(root.rglob('manifest.json')):
        runs += 1
        directory = manifest.parent
        try:
            report = verify(directory)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            report = {'valid': False, 'error': str(exc)}
        if not report['valid']:
            failures[directory.relative_to(root).as_posix()] = report
    return {'valid': runs > 0 and not failures, 'runs': runs,
            'verified': runs - len(failures), 'failures': failures}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, nargs='?', default=Path('evidence'))
    report = audit(parser.parse_args().root)
    print(canonical(report).decode(), end='')
    return 0 if report['valid'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
