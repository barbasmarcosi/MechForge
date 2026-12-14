# E070 — Typed planar machine and load transfer

The [development request](../../examples/requirements-to-machine-typed.json) asks for four
simultaneous outputs from one 60 rpm drive. The engine searches 81 candidates and checks
the selected architecture with the native solver, the closed-form verifier and Chrono.

| Output | Measured |
|---|---:|
| Shaft | −120 rpm |
| Slider | 40.0000 mm stroke |
| Rocker | 0.589455 rad stroke |
| Inclined yoke | 19.9995 mm sampled stroke |

The STEP compound and ten individual solids were re-imported and checked against the proxy
geometry and the analytic mass model. Chrono's maximum world-force discrepancy over the
revolute, guide and slot reactions was 1.198e-8 N. The transfer recorded 145 poses per body.
The maximum model-equilibrium residual was 1.24e-16 N in force and 4.21e-17 N·m in moment.
The load check's tolerance was declared as 1e-8 in the respective SI units.

The [summary](summary.json) and [package](run.zip) preserve the source and artifact hashes,
all candidates, the sampled trajectories and load systems, the BOM and the STEP files.
The loads refer to ideal joints and homogeneous proxy bodies. Structural stress, supports
and material strength remain open.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/requirements-to-machine-typed.json --out build/typed-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/typed-replay
```
