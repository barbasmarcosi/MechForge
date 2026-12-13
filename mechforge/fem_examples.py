"""E019 fem_solid request: five STEP -> Gmsh -> CalculiX cases with closed-form references.

Tolerances fixed before the first run of this request: deflection/twist and stresses within 2 %
of the beam/torsion closed forms, equilibrium to 1e-6 of the applied load, and less than 0.5 %
change between the two finest meshes. Steel-like constants are assumed, not a specified material.
"""
import json
import sys

BAR = {'section': 'rect', 'length_m': .1, 'width_m': .01, 'height_m': .01}
SHAFT = {'section': 'circle', 'length_m': .1, 'diameter_m': .01}


def request():
    cases = [dict(BAR, id='bar_cantilever', analysis='cantilever_tip_force', force_n=100.),
             dict(BAR, id='bar_simply_supported', analysis='simply_supported_uniform', force_n=1000.),
             dict(SHAFT, id='shaft_bending', analysis='cantilever_tip_force', force_n=100.),
             dict(SHAFT, id='shaft_torsion', analysis='cantilever_torque', torque_nm=10.),
             dict(SHAFT, id='shaft_combined', analysis='cantilever_force_and_torque', force_n=100., torque_nm=10.)]
    return {'schema_version': 1, 'task': 'fem_solid', 'spec': {
        'material': {'young_pa': 210e9, 'poisson': .3}, 'cases': cases, 'mesh_divisions': [3, 4, 6],
        'tolerances': {'displacement_rel': .02, 'stress_rel': .02, 'equilibrium_rel': 1e-6, 'convergence_rel': .005},
        'timeout_s': 1800}}


def main():
    from pathlib import Path
    from .run import execute
    out = Path(sys.argv[2])
    manifest = execute(request(), out)
    res = json.loads((out / 'result.json').read_text())
    print(json.dumps({'status': manifest['status'], 'failed': res['summary']['failed_checks']}, indent=1))


if __name__ == '__main__':
    main()
