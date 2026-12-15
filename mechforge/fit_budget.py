"""E075: bore-size budget for nominal axial insertion and archived gear clearance."""
import json
import math
from zipfile import ZipFile

from .run import digest, verify
from .stepped_shaft import ROOT, _source

LIMITATIONS = [
    'The insertion bound assumes rigid coaxial passage through the driven bearing journal.',
    'The mesh bound uses the archived nominal sweep and subtracts an explicit relative radial error budget.',
    'Free radial motion of the wheel on the seat is bounded by half the largest diametral clearance. '
    'This assumes the archived gear phase and excludes unchecked tilt or angular error.',
    'The scenarios allocate margin. They do not specify an actual bore tolerance or qualify retention, '
    'elastic support, assembly temperature or an operating load case.',
]


def bore_window(pass_max, seat_min, gear_clearance_mm, scenario):
    """Return the allowed bore interval with inclusive entry and strict mesh clearance."""
    fields = {'id', 'installation_margin_mm', 'other_radial_error_mm', 'remaining_clearance_mm'}
    if not isinstance(scenario, dict) or scenario.keys() != fields:
        raise ValueError('Declare installation margin, other radial error and remaining clearance')
    if not isinstance(scenario['id'], str) or not scenario['id'].strip():
        raise ValueError('Expected a scenario ID')
    for key in fields - {'id'}:
        value = scenario[key]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError('Expected a finite nonnegative scenario value: ' + key)
    radial = gear_clearance_mm - scenario['other_radial_error_mm'] - scenario['remaining_clearance_mm']
    lower = pass_max + scenario['installation_margin_mm']
    upper = seat_min + 2 * radial
    width = upper-lower
    return {**scenario, 'min_bore_mm': lower, 'max_bore_mm_exclusive': upper,
            'signed_width_mm': width, 'radial_allowance_for_bore_mm': radial,
            'status': 'window_exists' if width > 0 else 'empty_window'}


def _verified_fit_archive(spec):
    file = (ROOT / spec['stepped_archive']).resolve()
    if ROOT not in file.parents or file.suffix != '.zip' or digest(file.read_bytes()) != spec['archive_sha256']:
        raise ValueError('Expected the pinned E073-style archive')
    with ZipFile(file) as z:
        manifest = json.loads(z.read('manifest.json'))
        hashes = manifest['artifacts_sha256']
        if (manifest['task'] != 'stepped_shaft' or manifest['status'] != 'nominal_layout_verified'
                or len(z.namelist()) != len(hashes)+1 or set(z.namelist()) != hashes.keys() | {'manifest.json'}
                or any(digest(z.read(name)) != value for name, value in hashes.items())):
            raise ValueError('Unverified stepped shaft archive')
        return json.loads(z.read('request.json'))['spec'], json.loads(z.read('result.json'))


def verified_gear_sweeps(spec, shaft_request):
    row, _, base = _source(shaft_request)
    folder = (ROOT / spec['clearance_run']).resolve()
    if ROOT not in folder.parents or folder.parent != base:
        raise ValueError('Expected a clearance run for the same transmission')
    raw = (folder / 'manifest.json').read_bytes()
    if digest(raw) != spec['clearance_manifest_sha256'] or not verify(folder)['valid']:
        raise ValueError('Clearance source integrity failed')
    manifest = json.loads(raw)
    request = json.loads((folder / 'request.json').read_bytes())
    gears, = request['spec']['gear_runs']
    gear_folder = (ROOT / gears).resolve()
    if manifest['status'] != 'checks_passed' or manifest['task'] != 'collision_sweep' or gear_folder != base / '2_gears':
        raise ValueError('Expected a passing bound for the archived gear pair')
    result = json.loads((folder / 'result.json').read_bytes())
    gears = json.loads((gear_folder / 'result.json').read_bytes())
    placed = {item['id']: item for item in row['bom'] if item['id'].endswith('_gear')}
    phase = placed['driven_gear']['rotation_deg'] - placed['driver_gear']['rotation_deg']
    if (not math.isclose(math.radians(phase), gears['mesh']['driven_phase_rad'], abs_tol=1e-9)
            or not math.isclose(math.dist(placed['driver_gear']['axis_origin_m'][:2],
                                          placed['driven_gear']['axis_origin_m'][:2]),
                                gears['mesh']['nominal_center_distance_m'], abs_tol=1e-12)):
        raise ValueError('Gear phase or centers differ from the archived clearance run')
    return row, base, gears, result['pairs']


def clearance_mm(pair):
    bound = pair['sweep']['certified_lower_bound_m']
    if pair['sweep']['status'] != 'clear' or type(bound) not in (float, int) or not math.isfinite(bound) or bound <= 0:
        raise ValueError('The archived sweep has no positive lower bound')
    return 1000 * bound


def _clearance(spec, shaft_request):
    _, _, _, pairs = verified_gear_sweeps(spec, shaft_request)
    pair = next(p for p in pairs if p['id'] == spec['clearance_pair'])
    if pair['id'] != '2_gears:nominal':
        raise ValueError('Only the nominal clear sweep can be used for this stack')
    return clearance_mm(pair)


def search(spec):
    if spec.keys() != {'stepped_archive', 'archive_sha256', 'clearance_run', 'clearance_manifest_sha256',
                       'clearance_pair', 'scenarios'}:
        raise ValueError('Unexpected fit budget fields')
    request, shaft = _verified_fit_archive(spec)
    fit = shaft['fit_callouts']
    pass_max = fit['bearing_seat']['limits_mm'][1]
    seat_min = fit['gear_seat']['limits_mm'][0]
    nominal = shaft['gear_bore_check']['modeled_gear_bore_mm']
    if not any(e['side'] == 'lower' and e['passable'] for e in shaft['winner']['insertion']['gear']):
        raise ValueError('Expected the nominal lower entry to the driven gear seat')
    clearance = _clearance(spec, request)
    scenarios = spec['scenarios']
    if not isinstance(scenarios, list) or not 1 <= len(scenarios) <= 16:
        raise ValueError('Declare 1..16 margin scenarios')
    rows = [bore_window(pass_max, seat_min, clearance, scenario) for scenario in scenarios]
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate margin scenario')
    return {'schema_version': 1, 'summary': {'status': 'budget_evaluated'},
            'gear_clearance_lower_bound_mm': clearance,
            'bearing_journal_max_mm': pass_max, 'gear_seat_min_mm': seat_min,
            'modeled_gear_bore_mm': nominal, 'entry_margin_at_modeled_bore_mm': nominal - pass_max,
            'scenarios': rows, 'limitations': LIMITATIONS}
