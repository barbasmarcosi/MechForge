"""Diagnostic for the failed rotor checks in run/4_rotor: rerun the same rotor_modal request with
shear and/or gyroscopic effects switched off, to see which modelling term separates ROSS (Timoshenko,
gyroscopic) from the native Euler-Bernoulli reference on this short shaft (L/d = 6).
This does not change the pipeline's verdict: the run/4_rotor checks stay failed as executed.

Usage (from the repo root): python evidence/e028-transmission/diagnostics/rotor_effects.py OUT_DIR
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from mechforge.run import execute  # noqa: E402

base = json.loads((Path(__file__).resolve().parents[1] / 'run' / '4_rotor' / 'request.json').read_text())
out = Path(sys.argv[1]); summary = {}
for name, shear, gyro in (('as_run', True, True), ('no_shear', False, True), ('no_gyro', True, False), ('no_shear_no_gyro', False, False)):
    req = json.loads(json.dumps(base))
    req['spec']['shaft']['shear_effects'] = shear; req['spec']['shaft']['gyroscopic'] = gyro
    m = execute(req, out / name)
    r = json.loads((out / name / 'result.json').read_text())
    summary[name] = {'status': m['status'], 'ross_rest_rad_s': r['ross_rest_frequencies_rad_s'],
                     'native_eb_rad_s': r['references']['native_eb_fe_rad_s'][:2],
                     'checks': {c['check']: [c['value'], c['passed']] for c in r['checks']}}
print(json.dumps(summary, indent=1))
