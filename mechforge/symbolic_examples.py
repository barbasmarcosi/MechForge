"""E023 request: the E017 Chrono cases, re-checked against SymPy Mechanics / PyDy models."""
import argparse
import json
from pathlib import Path

from .chrono_examples import cases
from .run import execute


def request():
    out = []
    for cid, (split, req) in cases().items():
        if req['mode'] == 'forward':
            out.append({'id': cid, 'split': split, 'mode': 'forward', 'forward': req['forward']})
        else:
            out.append({'id': cid, 'split': split, 'mode': 'prescribed_speed', 'mechanism': req['mechanism'],
                        'rpm': req['rpm'], 'samples': req['samples']})
    return {'schema_version': 1, 'task': 'symbolic_crosscheck', 'spec': {'cases': out, 'trajectory_refinement': 10}}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('out', type=Path); a = ap.parse_args(argv)
    m = execute(request(), a.out); print(json.dumps({'status': m['status'], 'out': str(a.out)}))


if __name__ == '__main__':
    main()
