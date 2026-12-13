"""Export a verified IR winner to the existing Chrono comparison task."""
import argparse
import json
from pathlib import Path

from .chrono_examples import prescribed_request
from .ir import compile_design
from .run import canonical, verify


def comparison(folder):
    if not verify(folder)['valid']:
        raise ValueError('Source run failed artifact integrity')
    request = json.loads((folder/'request.json').read_bytes())
    result = json.loads((folder/'result.json').read_bytes())
    if request['task'] not in ('ir_search', 'ir_refine'):
        raise ValueError('Expected IR search or refinement')
    row = result['winner']
    if (result['summary']['status'] != 'candidate_found' or not row
            or row['failures'] or row['verification']['failures']):
        raise ValueError('Expected verified winner')
    grid = request['spec'] if request['task'] == 'ir_search' else request['spec']['grid']
    graph, outputs = compile_design(row['design'], grid['material'])
    if outputs != row['outputs']:
        raise ValueError('Compiled output metadata differs from archive')
    graph['loads'] = row['case']['loads']
    if row['samples'] > 500:
        raise ValueError('Archived sample count exceeds Chrono task budget')
    spec = prescribed_request(graph, row['case']['rpm'], row['samples'])
    return dict(schema_version=1, task='chrono_dynamics', spec=spec)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    payload = canonical(comparison(args.source))
    with args.destination.open('xb') as stream:
        stream.write(payload)
