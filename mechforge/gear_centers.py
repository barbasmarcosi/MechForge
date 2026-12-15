"""E076: compare archived center distances against fit, mesh and shaft gates."""
import json
import math

from .axial_install import evaluate as install
from .fit_budget import _verified_fit_archive, bore_window, clearance_mm, verified_gear_sweeps
from .run import canonical, digest
from .shaft import search as shaft_search
from .stepped_shaft import ROOT
from .stepped_shaft_screen import screen as stepped_screen

LIMITATIONS = [
    'Compares only archived gear sweeps at their tested centers and phases.',
    'The bore interval is a design constraint for a future bore. The STEP retains the archived gear shape.',
    'Operating contact and shaft forces use ideal involute geometry with the original factored torque. '
    'Bore manufacture, torque retention, load-dependent alignment and physical assembly remain open.',
]


def operating_mesh(gear, center_m, torque_nm):
    alpha = math.radians(gear['pressure_angle_deg'])
    base = [r*math.cos(alpha) for r in gear['pitch_radius_m']]
    if not center_m > sum(base) or torque_nm <= 0:
        raise ValueError('Operating centers or torque lie outside the supported involute mesh')
    working_angle = math.acos(sum(base)/center_m)
    path = (sum(math.sqrt(t*t-b*b) for t, b in zip(gear['tip_radius_m'], base))
            - center_m*math.sin(working_angle))
    pitch = math.pi * gear['module_m'] * math.cos(alpha)
    ratio = path/pitch
    pitch_radii = [center_m*z/sum(gear['teeth']) for z in gear['teeth']]
    tangential = torque_nm / pitch_radii[1]
    return {'center_m': center_m, 'working_pressure_angle_deg': math.degrees(working_angle),
            'contact_ratio': ratio, 'working_pitch_radii_m': pitch_radii,
            'tangential_force_n': tangential, 'radial_force_n': tangential*math.tan(working_angle)}


def _shaft_screens(layout, selected, mesh):
    force = [mesh['tangential_force_n'], mesh['radial_force_n']]
    driver_request = layout['supports']['driver']['request']
    driven_request = selected['source_load_case']

    def load(request):
        radial, = request['radial_loads']
        return {**request, 'radial_loads': [{**radial, 'force_n': force}]}

    driver = shaft_search(load(driver_request))['candidates'][0]
    support_z = [sum(selected['stations_mm'][key])/2 for key in ('lower', 'upper')]
    driven = stepped_screen(selected['zones_mm'], support_z, load(driven_request))
    failed = ['driver:' + reason for reason in driver['failures']]
    if driven['peak_nominal_stress']['von_mises_pa'] > driven_request['limits']['max_von_mises_pa']:
        failed.append('driven:nominal_stress')
    if driven['peak_deflection_m'] > driven_request['limits']['max_deflection_m']:
        failed.append('driven:deflection')
    return {'driver': driver, 'driven': driven, 'failures': failed}


def _trial(spec, gear, limits, layout, shaft, case, sweep, torque):
    label = case['case']
    nominal_clearance = clearance_mm(sweep)
    fit = shaft['fit_callouts']
    pass_max = fit['bearing_seat']['limits_mm'][1]
    seat_min = fit['gear_seat']['limits_mm'][0]
    budgets = [bore_window(pass_max, seat_min, nominal_clearance, scenario) for scenario in spec['scenarios']]
    lower = max(row['min_bore_mm'] for row in budgets)
    upper = min(row['max_bore_mm_exclusive'] for row in budgets)
    mesh = operating_mesh(gear, case['center_distance_m'], torque)
    shafts = _shaft_screens(layout, shaft['winner'], mesh)
    rim = min(gear['root_radius_m']) - upper/2000
    gates = {
        'bore_window': upper > lower,
        'contact_ratio': mesh['contact_ratio'] >= limits['min_contact_ratio'],
        'center_distance': mesh['center_m'] <= limits['max_center_distance_m'],
        'mesh_force': mesh['tangential_force_n'] <= limits['allowable_mesh_force_n'],
        'rim_at_largest_bore': upper > 0 and rim >= limits['min_rim_m'],
        'shaft_screens': not shafts['failures'],
    }
    return {'id': label, 'archived_clearance_lower_bound_mm': nominal_clearance, 'mesh': mesh,
            'scenarios': budgets, 'combined_bore_mm': {'lower': lower, 'upper_exclusive': upper, 'width': upper-lower},
            'min_rim_m': rim, 'shafts': shafts, 'gates': gates,
            'failures': [name for name, passed in gates.items() if not passed]}


def search(spec, out):
    fields = {'stepped_archive', 'archive_sha256', 'clearance_run', 'clearance_manifest_sha256',
              'installation_request', 'installation_request_sha256', 'scenarios'}
    if spec.keys() != fields:
        raise ValueError('Unexpected gear center fields')
    scenarios = spec['scenarios']
    if not isinstance(scenarios, list) or not 1 <= len(scenarios) <= 16:
        raise ValueError('Declare 1..16 design scenarios')
    shaft_request, shaft = _verified_fit_archive(spec)
    layout, base, gears, sweeps = verified_gear_sweeps(spec, shaft_request)
    path = (ROOT / spec['installation_request']).resolve()
    if ROOT not in path.parents:
        raise ValueError('Expected an installation request inside the repository')
    request = json.loads(path.read_bytes())
    if digest(canonical(request)) != spec['installation_request_sha256'] or request['task'] != 'axial_install':
        raise ValueError('Unexpected axial installation request')
    install_spec = request['spec']
    if any(install_spec[k] != spec[k] for k in ('stepped_archive', 'archive_sha256')):
        raise ValueError('Installation request does not reference this shaft layout')
    stage = json.loads((base/'1_stage/result.json').read_bytes())
    gear, limits = stage['winner']['gear'], stage['spec']['gear']
    if (gear['teeth'] != [g['teeth'] for g in gears['gears']]
            or not math.isclose(gear['center_distance_m'], gears['mesh']['nominal_center_distance_m'], abs_tol=1e-12)):
        raise ValueError('Gear screen and sweep identify different geometry')
    torque = max(c['peak_driven_torque_nm'] for c in stage['spec']['stage']['cases']) * limits['service_factor']
    by_pair = {p['id']: p for p in sweeps}
    rows = []
    for case in gears['mesh']['sweeps']:
        sweep = by_pair[f"2_gears:{case['case']}"]
        if sweep['sweep']['status'] != 'clear':
            rows.append({'id': case['case'], 'failures': ['archived_clearance_unavailable']})
            continue
        rows.append(_trial(spec, gear, limits, layout, shaft, case, sweep, torque))
    winner = None
    for row in sorted((r for r in rows if not r['failures']),
                      key=lambda r: abs(r['mesh']['center_m']-gear['center_distance_m'])):
        folder = out / row['id']
        folder.mkdir()
        proof = install(install_spec, folder, center_distance_m=row['mesh']['center_m'])
        (folder/'installation-result.json').write_bytes(canonical(proof))
        row['installation'] = {'status': proof['summary']['status'],
                               'result': f"{row['id']}/installation-result.json"}
        if proof['summary']['status'] == 'nominal_sequence_verified':
            winner = row
            break
        row['failures'].append('axial_installation')
    return {'schema_version': 1, 'summary': {'status': 'development_candidate' if winner else 'no_candidate'},
            'baseline_center_m': gear['center_distance_m'], 'candidates': rows, 'winner': winner,
            'limitations': LIMITATIONS}
