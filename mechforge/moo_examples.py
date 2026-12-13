"""E039 request: pymoo inside the stage search, on a larger grid than E024, scored by enumeration.

Fixed before the first run: grid of 10 modules x 72 driven tooth counts x 19 bores (13 680
points; E024 used 4 160), seeds 11-15 (E024 used 1-5), population 40 and 40 generations as in
E024, and the E024 limit: each seed's front must be feasible and reach at least 0.99 of the exact
front's normalised hypervolume.
"""
import argparse
import json
from pathlib import Path

from .complementary_examples import stage
from .run import execute


def request():
    s = stage(); s['gear'] = {**s['gear'], 'max_center_distance_m': .06}
    grid = {'modules_m': [3e-4, 4e-4, 5e-4, 6e-4, 7e-4, 8e-4, 1e-3, 1.25e-3, 1.5e-3, 2e-3],
            'driven_teeth': list(range(9, 81)),
            'diameters_m': [round(3e-3 + 5e-4 * i, 4) for i in range(19)]}
    return {'schema_version': 1, 'task': 'stage_moo', 'spec': {
        'stage': s, 'grid': grid, 'pymoo': {'seeds': [11, 12, 13, 14, 15], 'pop_size': 40, 'n_gen': 40},
        'reference': True, 'tolerances': {'hypervolume_ratio_min': .99}, 'timeout_s': 1800}}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('out', type=Path); a = ap.parse_args(argv)
    m = execute(request(), a.out); print(json.dumps({'status': m['status'], 'out': str(a.out)}))


if __name__ == '__main__':
    main()
