"""Finite sensitivity study using the E046 IR contract and archived E048 design."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
import sys
import time

import scipy

from mechforge import ir_refine
from mechforge.run import canonical, execute, verify


def scenarios(request, length):
    for delta, diameter, load in product((-.0001, .0001), (.99, 1.01), (.99, 1.01)):
        trial = deepcopy(request)
        spec = trial['spec']
        spec['options']['rod_m'] = [length + delta]
        output, = spec['requirement']['outputs']
        output['pin_diameter_m'] *= diameter
        output['load_n'] *= load
        yield trial


def study(out):
    start = time.perf_counter()
    archive = Path(__file__).parent.parent
    grid = archive/'e046-pin/240'
    proposal = archive/'e048-pressure/redesign'
    for folder in (grid, proposal):
        if not verify(folder)['valid']:
            raise ValueError('Invalid source manifest')
    request = json.loads((grid/'request.json').read_bytes())
    choices = [json.loads((folder/'result.json').read_bytes())['winner']['choice'][0]
               for folder in (proposal, grid)]
    seed = choices[0]
    if any(seed[key] != choices[1][key] for key in ('ratio', 'radius_m', 'axis_rad')) or seed['ratio'] != 1:
        raise ValueError('Requires a fixed direct-drive branch')
    request['spec']['options'].update(radius_m=[seed['radius_m']], stage_ratios=[])
    request['spec']['requirement']['outputs'][0]['axis_options_rad'] = [seed['axis_rad']]
    out.mkdir(parents=True, exist_ok=False)
    designs = []
    for i, length in enumerate((seed['rod_m'], .045, choices[1]['rod_m'])):
        corners = []
        for j, trial in enumerate(scenarios(request, length)):
            folder = out/f'design{i}-case{j}'
            execute(trial, folder)
            if not verify(folder)['valid']:
                raise ValueError('Invalid run manifest')
            result = json.loads((folder/'result.json').read_bytes())
            row, = result['candidates']
            check = ir_refine.pressure_check(trial['spec'], row, 3840, polish=True)
            corners.append(dict(run=folder.name, pressure=check, status=result['summary']['status'],
                                mass_kg=row['metrics']['moving_mass_kg'], failures=row['failures'],
                                passed=check['passed'] and result['summary']['status']=='candidate_found'))
        designs.append(dict(nominal_rod_m=length, corners=corners,
                            passes=sum(c['passed'] for c in corners),
                            worst_mass_kg=max(c['mass_kg'] for c in corners)))
    winner = min((d for d in designs if d['passes']==8), key=lambda d: d['worst_mass_kg'], default=None)
    summary = dict(schema_version=1, designs=designs, wall_s=time.perf_counter()-start,
                   winner_rod_m=winner['nominal_rod_m'] if winner else None,
                   scipy=scipy.__version__, python=platform.python_version(),
                   source_sha256={p.name: sha256(p.read_bytes()).hexdigest()
                                  for p in (Path(__file__), Path(ir_refine.__file__))})
    (out/'summary.json').write_bytes(canonical(summary))
    for design in designs:
        print(design['nominal_rod_m'], design['passes'], design['worst_mass_kg'],
              max(c['pressure']['peak_pa'] for c in design['corners']))
    print(summary['winner_rod_m'], summary['wall_s'])


if __name__ == '__main__':
    study(Path(sys.argv[1]))
