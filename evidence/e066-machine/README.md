# E066 — Requirements-to-Machine v1

This in-project development case declares two loaded operating conditions. It evaluates 12
candidates and selects a 20 mm crank with a 60 mm rod and two −2 signed stages. CAD-derived
mass properties feed the graph used by the native solver and the Chrono comparison. Both
comparison runs pass their predeclared tolerances. The largest driver torque discrepancy
is 3.08e-8 N·m across the two cases.

The [engineering report](run/report.md), [BOM](run/bom.json), [mechanism](run/mechanism.json),
[proxy assembly STEP](run/01-synthesis/cad/assembly.step) and [manifest](run/manifest.json)
are archived alongside the discarded designs and both full solver comparisons. The manifest
verifies every archived byte. The package demonstrates the model's limited computational scope.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
build/cad/Scripts/python.exe -m mechforge.run verify evidence/e066-machine/run
build/cad/Scripts/python.exe -m mechforge.run execute examples/requirements-to-machine.json --out build/machine-replay
```

STEP encodes export metadata, so reproduction is judged by the candidate and numeric checks.
