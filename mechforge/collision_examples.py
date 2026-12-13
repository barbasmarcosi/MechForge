"""E022 request: certified clearance sweeps for the E018 gear pairs plus an analytic orbit case."""
import argparse
import json
from pathlib import Path

from .run import execute

GEAR_RUNS = ['evidence/e018-cq-gears/runs/e015_pair_designed_backlash', 'evidence/e018-cq-gears/runs/e015_pair_zero_backlash']


def request():
    return {'schema_version': 1, 'task': 'collision_sweep', 'spec': {
        'tessellation': {'linear_m': 5e-7, 'angular_rad': 0.05},
        'floor_m': 5e-7, 'ccd_steps': 12, 'gear_runs': GEAR_RUNS,
        # centre distance cut by 60 um: the E018 gap formula gives about -3 um, so the teeth must touch
        'extra_cases': [{'run': GEAR_RUNS[0], 'label': 'center_minus_60um', 'center_delta_m': -6e-5}],
        'timeout_s': 1800}}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('out', type=Path); a = ap.parse_args(argv)
    m = execute(request(), a.out)
    print(json.dumps({'status': m['status'], 'out': str(a.out)}))


if __name__ == '__main__':
    main()
