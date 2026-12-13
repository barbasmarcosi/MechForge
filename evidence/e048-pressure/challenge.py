"""Run from the repository root with python -m evidence.e048-pressure.challenge."""
import json
from pathlib import Path

from mechforge.ir_refine import pressure_check
from mechforge.run import verify


def challenge(path):
    if not verify(path)['valid']:
        raise ValueError('Invalid run integrity')
    req = json.loads((path/'request.json').read_bytes())
    winner = json.loads((path/'result.json').read_bytes())['winner']
    if not winner:
        return {'status': 'no_winner'}
    return pressure_check(req['spec']['grid'], winner, 3840, polish=False)


if __name__ == '__main__':
    runs = [Path('evidence/e047-refine/nominal'), Path('evidence/e048-pressure/redesign')]
    print(json.dumps({run.as_posix(): challenge(run) for run in runs}, indent=2))
