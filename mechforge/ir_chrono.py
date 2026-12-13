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


def compare_pin_forces(source, run):
    """Check recorded world reactions on both slotted and rod-driven outputs."""
    import numpy as np
    from .ir import _pin_forces
    from .planar import Mechanism

    request = comparison(source)
    if not verify(run)['valid'] or json.loads((run/'request.json').read_bytes()) != request:
        raise ValueError('Chrono archive does not match the IR source')
    result = json.loads((run/'result.json').read_bytes())
    if result['summary']['status'] != 'comparison_passed':
        raise ValueError('Required Chrono comparison did not pass')
    spec = request['spec']
    graph = spec['mechanism']
    native = Mechanism(graph).simulate(spec['rpm'], spec['samples'])['rows'][1:]
    chrono = result['chrono_rows'][1:]
    if len(native) != len(chrono) or not native:
        raise ValueError('Incomplete comparison')
    outputs = json.loads((source/'result.json').read_bytes())['winner']['outputs']
    limit = spec['tolerances']['reaction_force_n']
    checks = {}
    for output in outputs:
        slot = output.get('kind') == 'yoke'
        kind, body = ('point_on_line', 'a') if slot else ('revolute', 'b')
        index, = [i for i, j in enumerate(graph['joints']) if j['kind'] == kind and j[body] == output['body']]
        forces = []
        for row in chrono:
            record, = [rec for rec in row['reactions'] if rec['joint_index'] == index]
            forces.append(record['force_on_b_n'])
        values = np.asarray(forces)
        if values.shape != (len(native), 2) or not np.isfinite(values).all():
            raise ValueError('Invalid reaction vectors')
        diff = (-values if slot else values) - _pin_forces(graph, output, native)
        error = float(np.max(np.abs(diff)))
        checks[output['id']] = dict(joint_index=index, samples=len(native), max_error_n=error,
                                    limit_n=limit, passed=error <= limit)
    return checks


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    payload = canonical(comparison(args.source))
    with args.destination.open('xb') as stream:
        stream.write(payload)
