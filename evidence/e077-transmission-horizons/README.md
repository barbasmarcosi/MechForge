# E077 — Signed ratios and shared simulation horizons

This development exercise extends the typed planar grammar, IR, native solver
and Chrono adapter. The same declarations feed topology pruning, simulation,
independent comparison, load transfer and the preliminary STEP/BOM package.
The two configurations are development cases within the existing typed planar
scope. E026 uses independently selected requirements.

| Configuration | Required outputs | Horizon and samples | Candidate record |
|---|---|---|---|
| Exact rational branches | +90 rpm rotary output and a 40 mm slider at 20 strokes/min | 6 motor turns at 60 rpm, 648 intervals | One of 16 passed |
| Real-valued rotary transmission | −84.8528 rpm rotary output | 1.25 s at 60 rpm, 128 intervals | One of 3 passed |

Each machine passed the closed-form/energy comparison, the Chrono comparison,
the sampled Newton–Euler load-balance gates and the re-imported proxy-solid
mass checks. Maximum Chrono driver-torque differences were 2.703 nN·m and
0.0872 nN·m respectively. The archives include original inputs, solver rows,
discarded candidates, geometry, package and manifests. Verification matched
19 and 15 artifact hashes respectively.

## Typed synthesis contract

The version-1 grammar accepts signed integers, explicit rational ratios
such as `{"numerator": -1, "denominator": 3}`, and finite nonzero JSON
floating-point values. A positive denominator is required in exact declarations.
The sign and magnitude encode output speed divided by input speed. Integers and
rational declarations preserve exact arithmetic through shaft composition.
Decimal-point syntax declares a real-valued model coefficient. Use the rational
object when periodic closure is part of the case. The grammar omits unity
stages because its empty chain already represents direct drive.

The common period includes intermediate shafts and is the least common multiple
of the composed shaft-rate denominators, in motor turns. The fastest body and
this period determine the sample requirement, capped at 3,600 intervals. A
real-valued topology requires `requirement.simulation_duration_s`. That input
applies to real-valued topologies in the search. Rational topologies use their
common period. Finite real-valued runs currently cover rotary outputs and keep
cycle closure undefined. A missing duration, unsupported periodic metrics
and sample budget exhaustion are explicit candidate outcomes.

The examples use ideal planar joints and constant prescribed speed. The
computed ratios do not specify physical transmission parts. Spatial and
multi-input synthesis, hardware support and the physical load path remain open.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-rational-branches.json --out build/e077-rational-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e077-rational-replay
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-real-ratio.json --out build/e077-real-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e077-real-replay
```

[Measured summary](summary.json) · [Exact rational archive](machine-rational-branches.zip) ·
[Real-valued archive](machine-real-ratio.zip)
