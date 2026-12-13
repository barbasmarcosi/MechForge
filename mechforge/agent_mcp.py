"""E024: local MCP server (stdio) exposing allowlisted MechForge tasks to an agent, with budgets.

Run:  python -m mechforge.agent_mcp WORKSPACE --tasks stage_screen,beam_fem --max-runs 6

The server speaks the Model Context Protocol over stdin/stdout (JSON-RPC 2.0, one message per
line; no third-party MCP package). It offers four tools:
  list_tasks       the allowlisted tasks and the remaining run budget
  execute          run one request into WORKSPACE/runs/<run_id> (new id each time)
  verify           check a run folder against its manifest
  read_result      the run's manifest status, summary and winner (bounded size)
Limits: only the allowlisted tasks, run ids [a-z0-9-]{1,40}, at most --max-runs executions, all
files under WORKSPACE, results truncated to --max-chars. Every request and response line is
appended unchanged to WORKSPACE/mcp-log.jsonl. No network, no model calls and no credentials:
the server only runs local MechForge code. Which agent drives it is outside this file.
"""
import argparse
import json
import re
import sys
import traceback
from pathlib import Path

PROTOCOL = '2025-06-18'
RUN_ID = re.compile(r'^[a-z0-9-]{1,40}$')


class Server:
    def __init__(self, workspace, tasks, max_runs, max_chars):
        self.ws = Path(workspace).resolve(); self.tasks = tasks; self.left = max_runs; self.max_chars = max_chars
        (self.ws / 'runs').mkdir(parents=True, exist_ok=True)
        self.log = open(self.ws / 'mcp-log.jsonl', 'a', buffering=1)

    def tools(self):
        run_id = {'type': 'string', 'pattern': RUN_ID.pattern}
        return [
            {'name': 'list_tasks', 'description': 'Allowlisted MechForge tasks and the remaining run budget.',
             'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False}},
            {'name': 'execute', 'description': 'Run one MechForge request ({schema_version, task, spec}) into a new run folder.',
             'inputSchema': {'type': 'object', 'properties': {'run_id': run_id, 'request': {'type': 'object'}},
                             'required': ['run_id', 'request'], 'additionalProperties': False}},
            {'name': 'verify', 'description': 'Check a run folder against its manifest hashes.',
             'inputSchema': {'type': 'object', 'properties': {'run_id': run_id}, 'required': ['run_id'], 'additionalProperties': False}},
            {'name': 'read_result', 'description': 'Status, summary, failures and winner of a run (truncated).',
             'inputSchema': {'type': 'object', 'properties': {'run_id': run_id}, 'required': ['run_id'], 'additionalProperties': False}}]

    def folder(self, run_id):
        if not isinstance(run_id, str) or not RUN_ID.match(run_id):
            raise ValueError('run_id must match ' + RUN_ID.pattern)
        return self.ws / 'runs' / run_id

    def call(self, name, args):
        from .run import execute, verify
        if name == 'list_tasks':
            return {'tasks': self.tasks, 'runs_left': self.left}
        if name == 'execute':
            req = args['request']; folder = self.folder(args['run_id'])
            if not isinstance(req, dict) or req.get('task') not in self.tasks:
                raise ValueError('task not allowlisted: %r' % (req.get('task') if isinstance(req, dict) else None))
            if self.left <= 0:
                raise ValueError('budget_exhausted: no runs left in this session')
            self.left -= 1
            manifest = execute(req, folder)
            return {'run_id': args['run_id'], 'status': manifest['status'], 'runs_left': self.left}
        if name == 'verify':
            return verify(self.folder(args['run_id']))
        if name == 'read_result':
            folder = self.folder(args['run_id'])
            m = json.loads((folder / 'manifest.json').read_text()); r = json.loads((folder / 'result.json').read_text())
            out = {'status': m['status'], 'summary': r.get('summary'), 'winner': r.get('winner'),
                   'candidate_failures': [c.get('failures') for c in r.get('candidates', [])][:50], 'limitations': m.get('limitations')}
            text = json.dumps(out, default=str)
            return out if len(text) <= self.max_chars else {'status': m['status'], 'truncated': True, 'text': text[:self.max_chars]}
        raise ValueError('unknown tool ' + str(name))

    def handle(self, msg):
        mid = msg.get('id'); method = msg.get('method')
        if method == 'initialize':
            return {'jsonrpc': '2.0', 'id': mid, 'result': {'protocolVersion': PROTOCOL, 'capabilities': {'tools': {}},
                                                              'serverInfo': {'name': 'mechforge', 'version': '0.1'}}}
        if mid is None:  # notifications (e.g. notifications/initialized) get no answer
            return None
        if method == 'tools/list':
            return {'jsonrpc': '2.0', 'id': mid, 'result': {'tools': self.tools()}}
        if method == 'tools/call':
            p = msg.get('params') or {}
            try:
                data = self.call(p.get('name'), p.get('arguments') or {}); err = False
            except Exception as exc:  # reported to the agent as a tool error, not a protocol error
                data = {'error': type(exc).__name__ + ': ' + str(exc)[:2000]}; err = True
                if not isinstance(exc, (ValueError, FileExistsError, FileNotFoundError, KeyError)):
                    data['traceback'] = traceback.format_exc()[-2000:]
            return {'jsonrpc': '2.0', 'id': mid, 'result': {'content': [{'type': 'text', 'text': json.dumps(data, default=str)}],
                                                              'structuredContent': data, 'isError': err}}
        return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'method not found'}}

    def serve(self, rfile, wfile):
        for line in rfile:
            if not line.strip():
                continue
            self.log.write(json.dumps({'in': line.rstrip('\n')}) + '\n')
            try:
                reply = self.handle(json.loads(line))
            except json.JSONDecodeError:
                reply = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'parse error'}}
            if reply is not None:
                text = json.dumps(reply, default=str)
                self.log.write(json.dumps({'out': text}) + '\n')
                wfile.write(text + '\n'); wfile.flush()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('workspace'); ap.add_argument('--tasks', required=True)
    ap.add_argument('--max-runs', type=int, default=6); ap.add_argument('--max-chars', type=int, default=20000)
    a = ap.parse_args(argv)
    if not 1 <= a.max_runs <= 100:
        raise SystemExit('--max-runs must be 1..100')
    out = sys.stdout; sys.stdout = sys.stderr  # nothing but protocol on the real stdout
    Server(a.workspace, a.tasks.split(','), a.max_runs, a.max_chars).serve(sys.stdin, out)


if __name__ == '__main__':
    main()
