"""E041: run the exported FMUs with FMPy and write fmu_results.json (run with the fmi venv's python, from this folder).

Model exchange (gated): FMPy's CVode, relative tolerance 1e-10, output every 2 ms for 0.2 s (E017/E033 grid).
Co-simulation (reported, not gated): the FMU's own solver, communication step 2 ms.
"""
import json
import sys
from pathlib import Path

import fmpy
from fmpy import read_model_description, simulate_fmu

here = Path(__file__).resolve().parent
out = {'fmpy': fmpy.__version__, 'python': sys.version.split()[0], 'models': {}}
for name, outs in (('Rotor', ['w']), ('Pendulum', ['theta', 'w', 'work'])):
    fmu = str(here / (name + '.fmu')); md = read_model_description(fmu)
    entry = {'fmi_version': md.fmiVersion, 'generation_tool': md.generationTool,
             'model_exchange': md.modelExchange is not None, 'co_simulation': md.coSimulation is not None}
    for kind, kw in (('ModelExchange', dict(solver='CVode', relative_tolerance=1e-10)), ('CoSimulation', {})):
        try:
            r = simulate_fmu(fmu, fmi_type=kind, start_time=0., stop_time=.2, output_interval=.002, output=outs, **kw)
            entry[kind] = {'time': r['time'].tolist(), **{k: r[k].tolist() for k in outs}}
        except Exception as exc:  # recorded, not hidden
            entry[kind] = {'error': type(exc).__name__ + ': ' + str(exc)[:1000]}
    out['models'][name] = entry
(here / 'fmu_results.json').write_text(json.dumps(out) + '\n')
print(json.dumps({m: {k: ('error' if 'error' in v else len(v['time'])) if isinstance(v, dict) else v
                     for k, v in e.items()} for m, e in out['models'].items()}, indent=1))
