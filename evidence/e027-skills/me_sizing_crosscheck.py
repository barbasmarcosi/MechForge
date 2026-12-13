"""Cross-check BaratiLab machine-element-sizing (me_sizing.py, pinned) against the native E013/E014 screens.

Usage (repo root, core interpreter): PYTHONPATH=. python evidence/e027-skills/me_sizing_crosscheck.py SKILL_REPO > me_sizing_crosscheck.out.json
The skill script is copied into a fresh empty directory and run with `python -I` (stdlib only; read
before running). Inputs cross the boundary in the skill's units (N, mm, N*mm, MPa) through Pint.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pint

from mechforge.shaft import evaluate
from mechforge.stage import search
from mechforge.complementary_examples import stage

PIN = '119b1a946e2ea43784f5d045057b59757a1a7dd1'
U = pint.UnitRegistry()


def main(repo):
    repo = Path(repo)
    head = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    if head != PIN:
        raise SystemExit('skill repo is not at the pinned commit ' + PIN)
    src = repo / 'skills/machine-element-sizing/scripts/me_sizing.py'
    out = {'skill_repo': 'BaratiLab/mechanical-engineering-skills', 'commit': head,
           'script_sha256': hashlib.sha256(src.read_bytes()).hexdigest(), 'rows': []}
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / 'me_sizing.py'; shutil.copy(src, script)

        def skill(*args):
            p = subprocess.run([sys.executable, '-I', str(script), *args], capture_output=True, text=True, cwd=tmp, timeout=60)
            if p.returncode:
                raise RuntimeError(p.stderr)
            return json.loads(p.stdout)

        spec = stage(); w = search(spec)['winner']; rpm = spec['stage']['cases'][0]['peak_driven_rpm']
        for k, s in enumerate(w['shafts']):
            side = s['side']; shaft_rpm = rpm / abs(spec['stage']['ratio']) if k == 0 else rpm
            for i, Fr in enumerate(s['support_loads_n']):
                r = skill('bearing', '--type', 'ball', '--Fr', repr(Fr), '--rpm', repr(shaft_rpm), '--hours', '10000', '--reliability', '0.9')
                c_skill = r['values']['C_required_N']; c_native = s['required_ball_bearing_C_n'][i]
                out['rows'].append({'check': f'{side}_support{i}_C_required', 'skill_n': c_skill, 'native_n': c_native,
                                    'rel_difference': abs(c_skill - c_native) / c_native})
            M = (s['peak_bending_nm'] * U.N * U.m).to('N*mm').magnitude
            T = (s['peak_torsion_nm'] * U.N * U.m).to('N*mm').magnitude
            # Rotating shaft: bending fully reversed, torque steady. AISI 1045 cold-drawn row of the skill's
            # references/materials.md (Sut 630, Sy 530 MPa); Kf = Kfs = 1 (no notch), so the diameter is optimistic.
            r = skill('shaft', '--Ma', repr(M), '--Tm', repr(T), '--Sut', '630', '--Sy', '530', '--n', '1.5')
            d_mm = r['values']['d_required_mm']; ny = r['checks'][0]['value']
            vm_skill = (530 / ny * U.MPa).to('Pa').magnitude
            req = {**spec['shaft'][side], 'rpm': shaft_rpm, 'radial_loads': [{'x_m': .015, 'force_n': [w['gear']['factored_tangential_force_n'], w['gear']['factored_radial_force_n']]}],
                   'torques': [{'x_m': 0., 'torque_nm': s['peak_torsion_nm']}, {'x_m': .015, 'torque_nm': -s['peak_torsion_nm']}]}
            vm_native = evaluate(req, (d_mm * U.mm).to('m').magnitude)['peak_von_mises_pa']
            # The skill prints n_y rounded to 3 decimals, so compare the native n_y at the same diameter
            # against that printed value with the rounding half-width 5e-4.
            ny_native = 530e6 / vm_native
            out['rows'].append({'check': f'{side}_von_mises_at_skill_diameter', 'skill_pa': vm_skill, 'native_pa': vm_native,
                                'rel_difference': abs(vm_skill - vm_native) / vm_native, 'diameter_mm': d_mm,
                                'skill_n_y_printed': ny, 'native_n_y': ny_native, 'rounding_half_width': 5e-4,
                                'within_rounding': abs(ny_native - ny) <= 5e-4})
            out['rows'].append({'check': f'{side}_de_goodman_diameter', 'informational': True, 'd_required_mm': d_mm,
                                'Se_MPa': r['values']['Se_MPa'], 'native_bore_mm': w['bore_m'] * 1e3,
                                'assumptions': 'AISI 1045 cold-drawn from the skill table, Kf=Kfs=1, reliability 0.99, n=1.5'})
    out['limit_rel'] = 1e-9
    out['failed'] = [r['check'] for r in out['rows'] if not r.get('informational')
                     and not (r['rel_difference'] <= 1e-9 or r.get('within_rounding'))]
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
