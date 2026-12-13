"""E040 runner: two scripted agent sessions over the MechForge MCP server. Writes run/<case>/ and summary.json."""
import json
import platform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mechforge.agent_loop import CASES, CHECK_REL, run  # noqa: E402

here = Path(__file__).resolve().parent
out = {'python': platform.python_version(), 'check_rel_limit': CHECK_REL, 'cases': {}}
for case in ('nominal', 'overload'):
    out['cases'][case] = {'config': CASES[case], 'outcome': run(here / 'run' / case, case)}
n, o = out['cases']['nominal']['outcome'], out['cases']['overload']['outcome']
out['criteria'] = {
    'nominal_stops_on_candidate': n['stop'] == 'candidate_found',
    'nominal_independent_check': bool(n.get('independent_check_passed')),
    'nominal_runs_verified': bool(n.get('runs_verified')),
    'overload_stops_without_candidate': o['stop'] in ('budget_exhausted', 'no_permitted_revision_left'),
}
out['status'] = 'pass' if all(out['criteria'].values()) else 'fail'
(here / 'summary.json').write_text(json.dumps(out, indent=1, default=str) + '\n')
print(json.dumps(out, indent=1, default=str))
