"""Requests for the ir_search task (E045). The development requirement was used while writing
mechforge/ir.py. The unseen requirement is declared in evidence/e045-ir/README.md and was committed
before it was ever run."""
import json
import math
import sys

MATERIAL = dict(density_kg_m3=7850., link_width_m=.008, link_thickness_m=.004, rotor_radius_m=.01, rotor_thickness_m=.004,
                slider_width_m=.02, slider_height_m=.012, slider_thickness_m=.008)
TOL = {'pose': 1e-9, 'torque_nm': 1e-8}


def development():
    req = {'motor_rpm': 60., 'peak_torque_nm_max': 1.0, 'outputs': [
        {'id': 'a', 'strokes_per_min': 60., 'stroke_m': {'min': .039, 'max': .041}, 'load_n': 10., 'axis_options_rad': [0.]},
        {'id': 'b', 'strokes_per_min': 120., 'stroke_m': {'min': .029, 'max': .031}, 'load_n': 5., 'axis_options_rad': [0., math.pi]}]}
    opt = {'radius_m': [.015, .02], 'rod_m': [.05, .06], 'stage_ratios': [-2, -3], 'stage_spacing_m': .03}
    return {'schema_version': 1, 'requirement': req, 'options': opt, 'material': MATERIAL, 'samples_per_output_cycle': 120,
            'max_candidates': 64, 'verify_tolerances': dict(TOL)}


def unseen():
    req = {'motor_rpm': 50., 'peak_torque_nm_max': 1.5, 'outputs': [
        {'id': 'press', 'strokes_per_min': 150., 'stroke_m': {'min': .024, 'max': .026}, 'load_n': 12., 'axis_options_rad': [0., math.pi]},
        {'id': 'feeder', 'strokes_per_min': 50., 'stroke_m': {'min': .038, 'max': .042}, 'load_n': 6., 'axis_options_rad': [0.]},
        {'id': 'ejector', 'strokes_per_min': 100., 'stroke_m': {'min': .018, 'max': .022}, 'load_n': 4., 'axis_options_rad': [0.]}]}
    opt = {'radius_m': [.01, .0125, .02], 'rod_m': [.06], 'stage_ratios': [-2, -3], 'stage_spacing_m': .03}
    return {'schema_version': 1, 'requirement': req, 'options': opt, 'material': MATERIAL, 'samples_per_output_cycle': 120,
            'max_candidates': 64, 'verify_tolerances': dict(TOL)}


if __name__ == '__main__':
    print(json.dumps({'schema_version': 1, 'task': 'ir_search', 'spec': {'development': development, 'unseen': unseen}[sys.argv[1]]()}, indent=1))
