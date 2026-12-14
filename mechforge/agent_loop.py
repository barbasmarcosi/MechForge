"""E024: a scripted, deterministic agent that drives mechforge.agent_mcp over MCP stdio.

It stands in for a language-model agent so that the tool surface, the budgets and the stop
conditions can be exercised and recorded without model calls, keys or billing. Its policy is the
documented agent loop (docs/AGENT_INTERFACE.md): propose a bounded request, execute, read the
failures, revise only permitted parameters, keep every request, stop on candidate or budget.

Scenario 'stage': stage_screen for the E014 stage. The only permitted revision is to add the next
bore from a fixed ladder; loads, ratio, gear options and limits are never touched. When a
candidate appears, the driven shaft is checked with a different solver (beam_fem, the native beam
finite element model) and both run folders are verified.

Usage: python -m mechforge.agent_loop WORKSPACE CASE   (CASE: nominal | overload)
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from .complementary_examples import stage

LADDER_M = [.003, .004, .005, .006]
CASES = {
    # fixed before the E040 run: nominal load of E014; overload = ten times the driven torque with a
    # 3-run budget, to record a stop case
    'nominal': {'torque_factor': 1., 'max_runs': 6},
    'overload': {'torque_factor': 10., 'max_runs': 3},
}
CHECK_REL = 1e-6  # beam_fem vs stage screen deflection (both Euler-Bernoulli, so they must agree closely)


class Client:
    def __init__(self, workspace, tasks, max_runs, *, client_name='mechforge-scripted'):
        root = Path(__file__).resolve().parents[1]
        self.proc = subprocess.Popen([sys.executable, '-m', 'mechforge.agent_mcp', str(workspace), '--tasks', ','.join(tasks),
                                      '--max-runs', str(max_runs)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=root, bufsize=1)
        self.n = 0
        self.rpc('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': client_name, 'version': '0.1'}})
        self.proc.stdin.write(json.dumps({'jsonrpc': '2.0', 'method': 'notifications/initialized'}) + '\n')

    def rpc(self, method, params):
        self.n += 1
        self.proc.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': self.n, 'method': method, 'params': params}) + '\n')
        reply = json.loads(self.proc.stdout.readline())
        if 'error' in reply:
            raise RuntimeError(reply['error'])
        return reply['result']

    def tool(self, name, **args):
        r = self.rpc('tools/call', {'name': name, 'arguments': args})
        return r['isError'], r['structuredContent']

    def close(self):
        self.proc.stdin.close(); self.proc.wait(timeout=60)


def run(workspace, case):
    ws = Path(workspace); ws.mkdir(parents=True, exist_ok=False)
    cfg = CASES[case]; log = open(ws / 'agent-decisions.jsonl', 'w')
    def note(**kw):
        log.write(json.dumps(kw, default=str) + '\n'); log.flush()
    spec = stage(); spec['stage'] = {**spec['stage'], 'cases': [{**c, 'peak_driven_torque_nm': c['peak_driven_torque_nm'] * cfg['torque_factor']}
                                                                for c in spec['stage']['cases']]}
    c = Client(ws, ['stage_screen', 'beam_fem'], cfg['max_runs'])
    tools = [t['name'] for t in c.rpc('tools/list', {})['tools']]; note(step='tools', tools=tools)
    # the allowlist must refuse other tasks; this call is part of the record, not a revision
    err, data = c.tool('execute', run_id='not-allowed', request={'schema_version': 1, 'task': 'gear_cad', 'spec': {}})
    note(step='allowlist_probe', is_error=err, response=data)
    outcome = None
    for i in range(len(LADDER_M)):
        bores = LADDER_M[:i + 1]; rid = 'stage-%02d' % (i + 1)
        req = {'schema_version': 1, 'task': 'stage_screen', 'spec': {**spec, 'diameters_m': bores}}
        err, data = c.tool('execute', run_id=rid, request=req)
        note(step='execute', run_id=rid, bores_m=bores, is_error=err, response=data)
        if err:
            outcome = {'stop': 'budget_exhausted' if 'budget_exhausted' in data.get('error', '') else 'tool_error', 'detail': data}; break
        err, res = c.tool('read_result', run_id=rid)
        fails = sorted({f for fl in res.get('candidate_failures', []) for f in (fl or [])})
        note(step='read_result', run_id=rid, status=res.get('status'), distinct_failures=fails)
        if res.get('winner'):
            w = res['winner']; d = w['bore_m']; driven = next(s for s in w['shafts'] if s['side'] == 'driven')
            g = w['gear']; P = math.hypot(g['factored_tangential_force_n'], g['factored_radial_force_n'])
            sup = spec['shaft']['driven']; L = sup['span_m']
            beam = {'schema_version': 1, 'task': 'beam_fem', 'spec': {'length_m': L, 'young_pa': sup['young_pa'], 'second_moment_m4': math.pi * d ** 4 / 64,
                                                                      'elements': 20, 'support': 'simple', 'point_loads': [{'x_m': L / 2, 'force_n': -P}]}}
            err, data = c.tool('execute', run_id='check-beam', request=beam); note(step='execute', run_id='check-beam', is_error=err, response=data)
            if err:
                outcome = {'stop': 'check_not_run', 'detail': data}; break
            _, chk = c.tool('read_result', run_id='check-beam'); note(step='read_result', run_id='check-beam', status=chk.get('status'))
            fem = chk['winner']['max_nodal_deflection_m']
            rel = abs(fem - driven['peak_deflection_m']) / driven['peak_deflection_m']
            verified = [c.tool('verify', run_id=r)[1] for r in (rid, 'check-beam')]
            outcome = {'stop': 'candidate_found', 'run_id': rid, 'bore_m': d, 'teeth': g['teeth'], 'module_m': g['module_m'],
                       'screen_driven_deflection_m': driven['peak_deflection_m'], 'beam_fem_deflection_m': fem,
                       'independent_check_rel': rel, 'independent_check_passed': rel <= CHECK_REL,
                       'runs_verified': all(v.get('valid') for v in verified)}
            break
    else:
        outcome = {'stop': 'no_permitted_revision_left'}
    note(step='stop', **outcome)
    c.close(); log.close()
    return outcome


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1], sys.argv[2]), indent=1, default=str))
