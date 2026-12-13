import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mechforge.complementary_examples import stage

ROOT = Path(__file__).resolve().parents[1]


class AgentMcpTest(unittest.TestCase):
    def session(self, ws, lines, max_runs=1):
        proc = subprocess.run([sys.executable, '-m', 'mechforge.agent_mcp', ws, '--tasks', 'stage_screen', '--max-runs', str(max_runs)],
                              input=''.join(json.dumps(m) + '\n' for m in lines), capture_output=True, text=True, cwd=ROOT, timeout=300)
        return [json.loads(x) for x in proc.stdout.splitlines()]

    def test_protocol_allowlist_budget(self):
        s = stage(); s['diameters_m'] = [.005]
        req = {'schema_version': 1, 'task': 'stage_screen', 'spec': s}
        call = lambda i, name, args: {'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}}
        with tempfile.TemporaryDirectory() as ws:
            out = self.session(ws, [
                {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}}},
                {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list', 'params': {}},
                call(3, 'execute', {'run_id': 'x', 'request': {**req, 'task': 'gear_cad'}}),
                call(4, 'execute', {'run_id': '../escape', 'request': req}),
                call(5, 'execute', {'run_id': 'a', 'request': req}),
                call(6, 'execute', {'run_id': 'b', 'request': req}),
                call(7, 'verify', {'run_id': 'a'}),
                {'jsonrpc': '2.0', 'id': 8, 'method': 'nope'}])
            self.assertEqual([m['id'] for m in out], [1, 2, 3, 4, 5, 6, 7, 8])  # the notification gets no answer
            self.assertEqual(out[0]['result']['protocolVersion'], '2025-06-18')
            self.assertEqual({t['name'] for t in out[1]['result']['tools']}, {'list_tasks', 'execute', 'verify', 'read_result'})
            self.assertTrue(out[2]['result']['isError']); self.assertIn('not allowlisted', out[2]['result']['structuredContent']['error'])
            self.assertTrue(out[3]['result']['isError'])
            self.assertFalse(out[4]['result']['isError']); self.assertEqual(out[4]['result']['structuredContent']['status'], 'candidate_found')
            self.assertIn('budget_exhausted', out[5]['result']['structuredContent']['error'])
            self.assertTrue(out[6]['result']['structuredContent']['valid'])
            self.assertEqual(out[7]['error']['code'], -32601)
            self.assertFalse((Path(ws) / 'runs' / 'b').exists())
            self.assertGreaterEqual(len((Path(ws) / 'mcp-log.jsonl').read_text().splitlines()), 17)


if __name__ == '__main__':
    unittest.main()
