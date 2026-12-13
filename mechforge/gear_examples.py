"""E018 gear_cad requests: the E015 36/18, module 0.5 mm pair, with and without designed backlash."""
import json
import sys


def request(backlash):
    return {'schema_version': 1, 'task': 'gear_cad', 'spec': {
        'module_m': 5e-4, 'teeth': [18, 36], 'width_m': 4e-3, 'bore_m': 5e-3, 'density_kg_m3': 7850.,
        'pressure_angle_deg': 20., 'cq_gears_backlash': backlash, 'mesh_samples': 12, 'center_delta_m': 2e-5,
        'geometry_tolerance_m': 5e-6, 'timeout_s': 1800}}


def cases():
    # 0.1099 * m * tan(20 deg) = 0.02 mm thinner teeth on each gear
    return {'e015_pair_zero_backlash': request(0.), 'e015_pair_designed_backlash': request(0.1099)}


def main():
    from pathlib import Path
    from .run import execute
    out = Path(sys.argv[2]); summary = {}
    for name, req in cases().items():
        manifest = execute(req, out / name)
        import json as _j
        res = _j.loads((out / name / 'result.json').read_text())
        summary[name] = {'status': manifest['status'], 'failed_checks': res['summary']['failed_checks']}
    print(json.dumps(summary, indent=1, sort_keys=True))


if __name__ == '__main__':
    main()
