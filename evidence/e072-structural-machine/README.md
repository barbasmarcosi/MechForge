# E072 — Required solid comparison in one machine run

The [request](../../examples/requirements-to-machine-structural.json) sends the E070 four-output
development problem through synthesis, CAD packaging, Chrono, load balance and a required
Gmsh and CalculiX comparison of the selected machine's slider-crank rod. All six stages returned
`verified`. The solid run used sample 113 of 145. Its maximum normalized midsection stress error
was 0.01324%, and the change at the final mesh refinement was 0.01610%.

The archived FEM input pins the hashes of the exact packaged STEP, the load-transfer artifact and
the Chrono reference used in that run. All 50 artifacts passed the parent manifest check.
The [summary](summary.json) contains the declared and measured gates. The [raw run](run.zip)
contains the STEP files, solver output and evidence needed to inspect them.

The verification applies to a rectangular proxy and nominal axial stress in its central section.
Physical pin contact, local stress, fatigue, and manufacturing acceptance remain open.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/requirements-to-machine-structural.json --out build/structural-machine-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/structural-machine-replay
```
