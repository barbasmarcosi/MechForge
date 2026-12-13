"""E035 step 1 (cad venv, -I): tessellate the E028 run2 gear STEP files to STL and record B-rep volumes.
Usage: python -I export_stl.py OUTDIR > export.out.json   (OUTDIR outside the repo; STL files are not committed)
Tessellation declared before running: linear 1e-3 mm, angular 0.05 rad."""
import hashlib
import json
import sys
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
run = ROOT / 'evidence/e028-transmission/run2/2_gears'
res = json.loads((run / 'result.json').read_text())
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rows = []
for g in res['gears']:
    step = run / 'cad' / g['step']['file']
    s = cq.importers.importStep(str(step)).val()
    stl = out / (step.stem + '.stl')
    cq.exporters.export(cq.Workplane().add(s), str(stl), tolerance=1e-3, angularTolerance=0.05)
    rows.append({'name': g['name'], 'step': str(step.relative_to(ROOT)), 'step_sha256': hashlib.sha256(step.read_bytes()).hexdigest(),
                 'stl': str(stl), 'stl_sha256': hashlib.sha256(stl.read_bytes()).hexdigest(), 'brep_volume_mm3': s.Volume()})
json.dump({'center_distance_mm': res['mesh']['nominal_center_distance_m'] * 1e3, 'driven_phase_rad': res['mesh']['driven_phase_rad'],
           'gears': rows}, sys.stdout, indent=1)
