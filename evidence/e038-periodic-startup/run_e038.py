"""E038: physical_screen with the multi-phase long startup and periodic speed check.

Usage (repo root, cad interpreter): PYTHONPATH=. python evidence/e038-periodic-startup/run_e038.py
Writes run/ (request, result, manifest) and prints a short summary.
"""
import json
from pathlib import Path

from mechforge.physical_examples import periodic_example
from mechforge.run import execute

HERE = Path(__file__).resolve().parent
manifest = execute({'schema_version': 1, 'task': 'physical_screen', 'spec': periodic_example()}, HERE / 'run')
r = json.loads((HERE / 'run/result.json').read_text())
rows = [c for c in r['candidates'] if 'periodic' in c]
out = {'status': manifest['status'], 'winner_motor': (r['winner'] or {}).get('motor_id'),
       'periodic': [{'motor_id': c['motor_id'], 'failures': c['failures'],
                     'phases': [{k: v for k, v in p.items() if k != 'trajectory'} for p in c['periodic']['phases']],
                     'phase_spread_fraction': c['periodic']['phase_spread_fraction'],
                     'refinement_fraction': c['periodic']['refinement_fraction'],
                     'refined_first_phase': c['periodic']['refined_first_phase']} for c in rows]}
print(json.dumps(out, indent=1))
