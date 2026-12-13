"""E024 request: optimization-profile tools on the E014 stage, the E013 shaft and the planar examples."""
import argparse
import json
from pathlib import Path

from .chrono_examples import loaded_fourbar
from .physical_examples import example
from .planar_examples import fourbar, geared_yoke, reciprocation
from .run import execute


def stage():
    support = dict(span_m=.03, young_pa=200e9, life_hours=10000., samples=100,
                   limits=dict(max_von_mises_pa=100e6, max_deflection_m=20e-6, max_refinement_m=1e-8))
    return dict(schema_version=1, stage=dict(ratio=-2, cases=[dict(peak_driven_rpm=180., peak_driven_torque_nm=.31668063134615104)]),
                gear=example()['gear'], shaft=dict(driver=support, driven=support), diameters_m=[.004, .005, .006, .008])


def request():
    grid = {'modules_m': [3e-4, 4e-4, 5e-4, 6e-4, 8e-4, 1e-3, 1.25e-3, 1.5e-3],
            'driven_teeth': list(range(9, 61)),
            'diameters_m': [3e-3, 4e-3, 5e-3, 6e-3, 7e-3, 8e-3, 9e-3, 10e-3, 11e-3, 12e-3],
            'winner_diameters_m': [.004, .005, .006, .008]}
    s = stage(); s['gear'] = {**s['gear'], 'max_center_distance_m': .06}
    graphs = {'fourbar': fourbar(), 'loaded_fourbar': loaded_fourbar(), 'slider_crank': reciprocation('slider_crank'),
              'scotch_yoke': reciprocation('scotch_yoke'), 'geared_yoke': geared_yoke()}
    return {'schema_version': 1, 'task': 'complementary_checks', 'spec': {
        'stage': s, 'grid': grid,
        'pymoo': {'seeds': [1, 2, 3, 4, 5], 'pop_size': 40, 'n_gen': 40},
        'salib': {'n': 4096, 'ishigami_n': 16384, 'seed': 7,
                  'relative_half_ranges': {'tangential_force_n': .10, 'span_m': .05, 'diameter_m': .005, 'young_pa': .05}},
        'openmdao': {'d0_m': .008, 'd_lower_m': .001, 'd_upper_m': .02},
        'graphs': graphs,
        'control': {'inertia_kg_m2': 2e-5, 'damping_n_m_s': 1e-4, 'kp_nm_s': 2e-3, 'ki_nm': 5e-2, 't_end_s': .5, 'samples': 501},
        'timeout_s': 900}}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('out', type=Path); a = ap.parse_args(argv)
    m = execute(request(), a.out); print(json.dumps({'status': m['status'], 'out': str(a.out)}))


if __name__ == '__main__':
    main()
