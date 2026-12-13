"""E020 rotor_modal requests. Tolerances fixed before the first ROSS run of these requests.

Plain shaft: steel-like d = 10 mm, L = 300 mm, pinned by 1e10 N/m bearings (rigid compared with
48EI/L^3 = 1.8e5 N/m). Jeffcott rotor: same shaft with a 60 x 10 mm disk at mid-span.
"""
import json
import sys

SHAFT = {'length_m': .3, 'diameter_m': .01, 'elements': 20, 'young_pa': 210e9, 'poisson': .3, 'density_kg_m3': 7850.,
         'shear_effects': True, 'rotary_inertia': True, 'gyroscopic': True}
BEARINGS = [{'node': 0, 'stiffness_n_m': 1e10, 'damping_n_s_m': 0.}, {'node': 20, 'stiffness_n_m': 1e10, 'damping_n_s_m': 0.}]
SPEEDS = [250. * k for k in range(9)]


def request(name):
    if name == 'plain_shaft':
        disks = []
        checks = [{'kind': 'rest_frequency_vs_closed_form', 'mode': 1, 'tolerance_rel': .01},
                  {'kind': 'rest_frequency_vs_closed_form', 'mode': 2, 'tolerance_rel': .01},
                  {'kind': 'rest_frequency_vs_native_fe', 'mode': 1, 'tolerance_rel': .01},
                  {'kind': 'rest_frequency_vs_native_fe', 'mode': 2, 'tolerance_rel': .01},
                  {'kind': 'critical_speed_matches_rest_frequency', 'mode': 1, 'tolerance_rel': .005}]
    else:
        disks = [{'node': 10, 'width_m': .01, 'inner_diameter_m': .01, 'outer_diameter_m': .06}]
        checks = [{'kind': 'rest_frequency_vs_native_fe', 'mode': 1, 'tolerance_rel': .01},
                  {'kind': 'rest_frequency_vs_native_fe', 'mode': 2, 'tolerance_rel': .02},
                  {'kind': 'critical_speed_matches_rest_frequency', 'mode': 1, 'tolerance_rel': .005},
                  {'kind': 'gyroscopic_split', 'backward_column': 2, 'forward_column': 3}]
    return {'schema_version': 1, 'task': 'rotor_modal', 'spec': {
        'shaft': dict(SHAFT), 'disks': disks, 'bearings': [dict(b) for b in BEARINGS], 'modes': 3,
        'campbell_speeds_rad_s': SPEEDS, 'campbell_frequencies': 4, 'tolerances': {}, 'checks': checks, 'timeout_s': 900}}


def main():
    from pathlib import Path
    from .run import execute
    out = Path(sys.argv[2]); summary = {}
    for name in ('plain_shaft', 'jeffcott_rotor'):
        manifest = execute(request(name), out / name)
        res = json.loads((out / name / 'result.json').read_text())
        summary[name] = {'status': manifest['status'], 'failed': res['summary']['failed_checks'],
                         'checks': [(c['check'], c['value']) for c in res['checks']]}
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
