"""Compare freecad.out.json with cadquery.out.json (declared gate: equal solid count and validity,
total and per-solid volume within 1e-6 relative). Writes compare.out.json next to this file."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
a = json.loads((HERE / 'freecad.out.json').read_text()); b = json.loads((HERE / 'cadquery.out.json').read_text())
rows = []
for x, y in zip(a['files'], b['files']):
    assert x['path'] == y['path'] and x['sha256'] == y['sha256']
    rel = abs(x['volume_mm3'] - y['volume_mm3']) / y['volume_mm3']
    per = max(abs(p - q) / q for p, q in zip(x['solid_volumes_mm3'], y['solid_volumes_mm3'])) if x['solids'] == y['solids'] else None
    ok = x['solids'] == y['solids'] and x['is_valid'] and y['is_valid'] and rel <= 1e-6 and per is not None and per <= 1e-6
    rows.append({'path': x['path'], 'solids': [x['solids'], y['solids']], 'valid': [x['is_valid'], y['is_valid']],
                 'volume_mm3': [x['volume_mm3'], y['volume_mm3']], 'total_rel_diff': rel, 'max_per_solid_rel_diff': per, 'passed': ok})
out = {'versions': {'freecad': a['versions'], 'cadquery': b['versions']}, 'tolerance_rel': 1e-6, 'files': rows,
       'all_passed': all(r['passed'] for r in rows)}
(HERE / 'compare.out.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
