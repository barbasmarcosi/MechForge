"""E028: one spur reduction stage taken from requirements to STEP, BOM and an engineering report.

Each step is an ordinary MechForge run (request, result, manifest) inside one output folder, so every
number in the report can be traced to the run that produced it:

  1 stage        native stage_screen: module, teeth and common bore from the requirements
  2 gears        CQ Gears solids for the winner (STEP, mass, inertia, mesh interference checks)
  3 hardware     cq_warehouse bearing for the winning bore (table dimensions, STEP)
  4 rotor        ROSS modal analysis of the driven shaft carrying the CAD gear
  5 clearance    python-fcl certified sweep of the gear pair through a full driven turn
  6 units        Pint audit of every run above

Then bom.json and report.md. A step that cannot run is reported as such; nothing is filled in.
Not done here: solid FEM of the shafts (fem_solid has no simply supported point-load case; the
native beam screen in step 1 is the shaft check), fatigue, housing, tolerances, lubrication.

Usage: python -m mechforge.transmission OUT_DIR_INSIDE_REPO [requirements.json]
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from .run import execute

ROOT = Path(__file__).resolve().parents[1]
# Bore -> bearing designation, from cq_warehouse's SKT table as used in E018. Only bores listed here
# can get a bearing; others stop the pipeline at step 3 rather than guessing a part.
BEARINGS = {5e-3: {'class': 'SingleRowDeepGrooveBallBearing', 'size': 'M5-16-5', 'type': 'SKT', 'designation': '625'}}


def requirements():
    """The E015 reduction: driven peak torque and speed from the E012 load report, as in E014."""
    support = dict(span_m=.03, young_pa=200e9, life_hours=10000., samples=100,
                   limits=dict(max_von_mises_pa=100e6, max_deflection_m=20e-6, max_refinement_m=1e-8))
    return {'name': 'e015_reduction_stage', 'ratio': -2,
            'load_cases': [dict(peak_driven_rpm=180., peak_driven_torque_nm=.31668063134615104)],
            'gear': dict(modules_m=[.0005, .001, .0015], driven_teeth=[12, 18, 20], max_center_distance_m=.05, min_contact_ratio=1.3,
                         bore_m=.004, min_rim_m=.001, allowable_mesh_force_n=200., service_factor=1.5),
            'shaft': {'driver': support, 'driven': support}, 'diameters_m': [.004, .005, .006, .008],
            'gear_width_m': 4e-3, 'density_kg_m3': 7850., 'young_pa': 200e9, 'poisson': .3,
            'backlash_cq_gears': 0.1099, 'bearing_stiffness_n_m': 1e10, 'shaft_elements': 20,
            'timeout_s': 1800}


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _run(req, folder, log):
    manifest = execute(req, folder)
    res = json.loads((folder / 'result.json').read_text())
    log.append({'step': folder.name, 'task': req['task'], 'status': manifest['status'],
                'manifest_sha256': _sha(folder / 'manifest.json'),
                'failed_checks': res.get('summary', {}).get('failed_checks', [])})
    return res


def pipeline(req, out):
    out = Path(out).resolve()
    if ROOT not in out.parents:
        raise ValueError('output folder must be inside the repository (the clearance step reads the gear run from there)')
    if out.exists():
        raise FileExistsError(out)
    out.mkdir(parents=True)
    (out / 'requirements.json').write_text(json.dumps(req, indent=1, sort_keys=True))
    log = []; notes = []

    # 1 stage
    stage_req = {'schema_version': 1, 'task': 'stage_screen', 'spec': {
        'schema_version': 1, 'stage': {'ratio': req['ratio'], 'cases': req['load_cases']}, 'gear': req['gear'],
        'shaft': req['shaft'], 'diameters_m': req['diameters_m']}}
    stage = _run(stage_req, out / '1_stage', log); w = stage['winner']
    if w is None:
        notes.append('No stage candidate meets the requirements; later steps not run.')
        return _finish(out, req, log, notes, None)
    g = w['gear']; bore = w['bore_m']

    # 2 gears
    gears = _run({'schema_version': 1, 'task': 'gear_cad', 'spec': {
        'module_m': g['module_m'], 'teeth': g['teeth'], 'width_m': req['gear_width_m'], 'bore_m': bore,
        'density_kg_m3': req['density_kg_m3'], 'pressure_angle_deg': g['pressure_angle_deg'],
        'cq_gears_backlash': req['backlash_cq_gears'], 'mesh_samples': 12, 'center_delta_m': 2e-5,
        'geometry_tolerance_m': 5e-6, 'timeout_s': req['timeout_s']}}, out / '2_gears', log)

    # 3 hardware
    hw = None
    bearing = next((v for k, v in BEARINGS.items() if abs(k - bore) < 1e-12), None)
    if bearing is None:
        notes.append(f'No bearing mapped for a {bore * 1e3:g} mm bore; hardware step not run.')
    else:
        hw = _run({'schema_version': 1, 'task': 'components', 'spec': {
            'items': [{'id': 'bearing_' + bearing['designation'], 'kind': 'bearing', 'class': bearing['class'],
                       'size': bearing['size'], 'type': bearing['type']}],
            'density_kg_m3': req['density_kg_m3'], 'shaft_diameter_m': bore, 'bearing_solids': 'separate',
            'timeout_s': 600}}, out / '3_hardware', log)

    # 4 rotor: driven shaft with the CAD driven gear at mid-span
    rotor = None
    if gears.get('gears'):
        dg = next(x for x in gears['gears'] if x['name'] == 'driven')['mass']; m = dg['mass_kg']; ip = dg['polar_inertia_kg_m2']
        # Thin-disk estimate of the diametral inertia from the CAD polar inertia: Id = Ip/2 + m w^2/12.
        Id = ip / 2 + m * req['gear_width_m'] ** 2 / 12
        n = req['shaft_elements']; span = req['shaft']['driven']['span_m']
        rotor = _run({'schema_version': 1, 'task': 'rotor_modal', 'spec': {
            'shaft': {'length_m': span, 'diameter_m': bore, 'elements': n, 'young_pa': req['young_pa'], 'poisson': req['poisson'],
                      'density_kg_m3': req['density_kg_m3'], 'shear_effects': True, 'rotary_inertia': True, 'gyroscopic': True},
            'disks': [{'node': n // 2, 'mass_kg': m, 'Id_kg_m2': Id, 'Ip_kg_m2': ip}],
            'bearings': [{'node': 0, 'stiffness_n_m': req['bearing_stiffness_n_m'], 'damping_n_s_m': 0.},
                         {'node': n, 'stiffness_n_m': req['bearing_stiffness_n_m'], 'damping_n_s_m': 0.}],
            'modes': 3, 'campbell_speeds_rad_s': [0., 500., 1000., 1500., 2000.], 'campbell_frequencies': 4, 'tolerances': {},
            # Timoshenko references (E029): the first run compared this L/d 6 shaft with Euler-Bernoulli and failed
            'checks': [{'kind': 'rest_frequency_vs_native_timoshenko', 'mode': 1, 'tolerance_rel': .01},
                       {'kind': 'rest_frequency_vs_native_timoshenko', 'mode': 2, 'tolerance_rel': .02},
                       {'kind': 'forward_critical_vs_native_timoshenko', 'mode': 1, 'tolerance_rel': .005}],
            'timeout_s': 900}}, out / '4_rotor', log)

    # 5 clearance
    clearance = None
    if gears.get('gears'):
        clearance = _run({'schema_version': 1, 'task': 'collision_sweep', 'spec': {
            'tessellation': {'linear_m': 5e-7, 'angular_rad': 0.05}, 'floor_m': 5e-7, 'ccd_steps': 0,
            'gear_runs': [str((out / '2_gears').relative_to(ROOT))], 'extra_cases': [], 'timeout_s': req['timeout_s']}},
            out / '5_clearance', log)

    # 6 units
    from . import units
    audit = [units.check_run(out / s['step']) for s in log]
    (out / '6_units.json').write_text(json.dumps(audit, indent=1, sort_keys=True))
    log.append({'step': '6_units', 'task': 'units_audit', 'status': 'unavailable' if any(a['status'] == 'unavailable' for a in audit)
                else ('checks_passed' if all(a['status'] == 'checks_passed' for a in audit) else 'checks_failed'),
                'failed_checks': [a['run'].rsplit('/', 1)[-1] + ':' + c for a in audit for c in a.get('failed_checks', [])]})
    return _finish(out, req, log, notes, {'stage': stage, 'gears': gears, 'hardware': hw, 'rotor': rotor, 'clearance': clearance})


def _bom(req, r):
    w = r['stage']['winner']; g = w['gear']; rows = []
    for gear in r['gears'].get('gears', []):
        rows.append({'item': f"{gear['name']} spur gear", 'qty': 1, 'spec': f"module {g['module_m'] * 1e3:g} mm, z={gear['teeth']}, "
                     f"face {req['gear_width_m'] * 1e3:g} mm, bore {w['bore_m'] * 1e3:g} mm, 20 deg",
                     'mass_kg': gear['mass']['mass_kg'], 'source': f"2_gears/{gear['step']['path']}",
                     'material': f"assumed density {req['density_kg_m3']:g} kg/m3, no grade specified"})
    for s in w['shafts']:
        rows.append({'item': f"{s['side']} shaft", 'qty': 1, 'spec': f"solid, d {s['diameter_m'] * 1e3:g} mm, bearing span "
                     f"{req['shaft'][s['side']]['span_m'] * 1e3:g} mm", 'mass_kg': None, 'source': '1_stage (no CAD)',
                     'material': f"assumed E {req['young_pa'] / 1e9:g} GPa, no grade specified"})
    hw = r['hardware']
    if hw and hw.get('components'):
        c = hw['components'][0]
        need = [x for s in w['shafts'] for x in s['required_ball_bearing_C_n']]
        rows.append({'item': f"deep-groove ball bearing {c['designation']}", 'qty': len(need),
                     'spec': f"{c['dimensions']['bore_d_m'] * 1e3:g} x {c['dimensions']['outer_D_m'] * 1e3:g} x "
                             f"{c['dimensions']['width_B_m'] * 1e3:g} mm", 'mass_kg': c['table_mass_kg'],
                     'source': f"3_hardware/{c['step']} ({c['source']} table {c['table']})",
                     'required_dynamic_rating_n': max(need),
                     'note': 'Required C is computed; no catalogue rating is compared (cq_warehouse withholds C).'})
    return rows


def _finish(out, req, log, notes, r):
    bom = _bom(req, r) if r and r['gears'].get('gears') else []
    (out / 'bom.json').write_text(json.dumps(bom, indent=1, sort_keys=True))
    summary = {'name': req['name'], 'steps': log, 'notes': notes,
               'failed': [s['step'] + ':' + c for s in log for c in s['failed_checks']]}
    (out / 'pipeline.json').write_text(json.dumps(summary, indent=1, sort_keys=True))
    (out / 'report.md').write_text(_report(req, log, notes, r, bom))
    return summary


def _report(req, log, notes, r, bom):
    L = [f"# Engineering report: {req['name']}", '',
         'Generated by mechforge.transmission from the runs in this folder. Preliminary design screen; '
         'not validated for manufacture or certified.', '', '## Steps', '', '| step | task | status | failed checks |', '|---|---|---|---|']
    for s in log:
        L.append(f"| {s['step']} | {s['task']} | {s['status']} | {', '.join(s['failed_checks']) or 'none'} |")
    L += [''] + [f'- {n}' for n in notes]
    if not r:
        return '\n'.join(L) + '\n'
    w = r['stage']['winner']; g = w['gear']
    L += ['', '## Requirements', '', f"- Speed ratio {req['ratio']} (driven / driver: the driven shaft turns twice as fast, in the opposite sense).",
          f"- Driven peak torque {max(c['peak_driven_torque_nm'] for c in req['load_cases']):.4f} N·m at "
          f"{max(c['peak_driven_rpm'] for c in req['load_cases']):g} rpm, service factor {req['gear']['service_factor']:g}.",
          f"- Shaft limits: von Mises {req['shaft']['driven']['limits']['max_von_mises_pa'] / 1e6:g} MPa, deflection "
          f"{req['shaft']['driven']['limits']['max_deflection_m'] * 1e6:g} µm; bearing life {req['shaft']['driven']['life_hours']:g} h.",
          '', '## Stage (step 1)', '',
          f"Module {g['module_m'] * 1e3:g} mm, teeth {g['teeth'][0]}/{g['teeth'][1]}, centre distance {g['center_distance_m'] * 1e3:.3f} mm, "
          f"contact ratio {g['contact_ratio']:.3f}, common bore {w['bore_m'] * 1e3:g} mm. Factored mesh force "
          f"{g['factored_tangential_force_n']:.2f} N tangential, {g['factored_radial_force_n']:.2f} N radial.", '',
          '| shaft | von Mises (MPa) | deflection (µm) | required bearing C (N) |', '|---|---|---|---|']
    for s in w['shafts']:
        L.append(f"| {s['side']} | {s['peak_von_mises_pa'] / 1e6:.2f} | {s['peak_deflection_m'] * 1e6:.3f} | {max(s['required_ball_bearing_C_n']):.1f} |")
    gr = r['gears']
    if gr.get('gears'):
        L += ['', '## Gear solids (step 2)', '']
        for x in gr['gears']:
            L.append(f"- {x['name']}: {x['teeth']} teeth, mass {x['mass']['mass_kg'] * 1e3:.3f} g, polar inertia "
                     f"{x['mass']['polar_inertia_kg_m2']:.4e} kg·m², valid solid {x['valid_solid']}, STEP `2_gears/{x['step']['path']}`.")
    hw = r['hardware']
    if hw and hw.get('components'):
        c = hw['components'][0]
        L += ['', '## Bearing (step 3)', '',
              f"{c['designation']} from {c['source']} table {c['table']}: "
              f"{c['dimensions']['bore_d_m'] * 1e3:g} x {c['dimensions']['outer_D_m'] * 1e3:g} x {c['dimensions']['width_B_m'] * 1e3:g} mm, "
              f"table mass {c['table_mass_kg'] * 1e3:g} g. Required dynamic rating from step 1: "
              f"{max(x for s in w['shafts'] for x in s['required_ball_bearing_C_n']):.1f} N; no catalogue rating is compared."]
        if c.get('bearing_solids') == 'separate':
            L.append(f"Exported as {c['solids']} separate solids (rings with ball-radius grooves, balls); "
                     'the grooves are a CAD proxy, not the real raceway profile.')
        if hw['summary']['failed_checks']:
            L.append(f"Failed: {', '.join(hw['summary']['failed_checks'])}. The STEP file for this part is not a usable solid; "
                     'use it for display only.')
    ro = r['rotor']
    if ro and ro.get('summary', {}).get('status', '').startswith('checks'):
        f1 = next((c['value'] for c in ro['checks'] if 'critical' in c['check']), None)
        L += ['', '## Driven shaft rotordynamics (step 4)', '',
              f"ROSS with the CAD driven gear at mid-span and bearings at {req['bearing_stiffness_n_m']:.0e} N/m (assumed, not a 625 rating). "
              f"Checks: {', '.join(c['check'] + ('' if c['passed'] else ' FAILED') for c in ro['checks'])}."]
        fr = ro.get('ross_rest_frequencies_rad_s')
        if fr:
            rpm = max(c['peak_driven_rpm'] for c in req['load_cases'])
            L.append(f"First natural frequency {fr[0]:.0f} rad/s ({fr[0] * 60 / (2 * math.pi):.0f} rpm), against {rpm:g} rpm in service.")
            refs = ro.get('references', {})
            if refs.get('native_timoshenko_fe_rad_s'):
                L.append(f"Native references, mode 1: Timoshenko {refs['native_timoshenko_fe_rad_s'][0]:.0f} rad/s, "
                         f"Euler-Bernoulli {refs['native_eb_fe_rad_s'][0]:.0f} rad/s, Timoshenko forward critical "
                         f"{refs['native_timoshenko_forward_critical_rad_s'][0]:.0f} rad/s.")
    cl = r['clearance']
    if cl and cl.get('pairs'):
        L += ['', '## Gear clearance (step 5)', '',
              'python-fcl distance sweep with a certified lower bound between samples; FCL continuous collision '
              '(ccd_steps 0) is not used here because it gave false contacts in E022.', '']
        for p in cl['pairs']:
            if p.get('id') == 'orbit_validation':
                continue
            sw = p.get('sweep', {}); lb = sw.get('certified_lower_bound_m')
            lbs = 'none' if lb is None else f"{lb * 1e6:.2f} µm"
            L.append(f"- {p.get('id')}: minimum sampled distance {sw.get('min_mesh_distance_m', float('nan')) * 1e6:.2f} µm, "
                     f"certified lower bound {lbs}, status {sw.get('status')}.")
    if bom:
        L += ['', '## Bill of materials', '', '| item | qty | specification | unit mass (g) | source |', '|---|---|---|---|---|']
        for b in bom:
            mass = '' if b['mass_kg'] is None else f"{b['mass_kg'] * 1e3:.2f}"
            L.append(f"| {b['item']} | {b['qty']} | {b['spec']} | {mass} | {b['source']} |")
    L += ['', '## Not covered', '', '- Fatigue (bending and contact), gear rating to ISO 6336 or AGMA 2001, notch factors, keys and fits.',
          '- Solid FEM of the shafts, housing, lubrication, tolerances and assembly order.',
          '- Bearing selection against a catalogue rating, bearing stiffness and play.',
          '- Material grades: densities and moduli are assumed constants.']
    return '\n'.join(L) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('out', type=Path); ap.add_argument('requirements', type=Path, nargs='?')
    a = ap.parse_args(argv)
    req = json.loads(a.requirements.read_text()) if a.requirements else requirements()
    print(json.dumps(pipeline(req, a.out), indent=1))


if __name__ == '__main__':
    main()
