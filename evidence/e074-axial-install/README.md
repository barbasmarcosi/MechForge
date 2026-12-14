# E074 — Nominal installation order for the E073 two-shaft stage

The runner pins E073 and reconstitutes the ten placed parts from the original STEP inputs and
the accepted replacement solids. All 62 solid centers and volumes match the archived stage.
It starts with the shafts on their archived axes and evaluates straight translations along the
declared routes. Cylinder envelopes bound sleeves and bearings. The gear envelopes extrude
the end-face profiles and retain their bores. The measured non-enclosed volume contributes
to each overlap bound.

The declared trial builds the driver side first. It fails when the driven lower bearing crosses
the parked driver lower bearing at a translation of −6 mm. The CAD intersection is **62.2484 mm³**.
The synthesized order installs the driven lower bearing before the driver lower bearing.
It passes all 28 moving-part pair checks with zero reported overlap bound and all 17 shaft checks.

The certificate uses the fixed nominal gear phases and one part moving at a time. It does not
resolve the bore fit, housing, axial retention, installation tools or physical assembly forces.

```powershell
build/cad/Scripts/python.exe -m mechforge.run execute examples/axial-install.json --out build/axial-install-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/axial-install-replay
```

[Ordered steps](assembly.md) · [Collision STEP](obstruction.step) · [Pair checks](summary.json) ·
[Complete run](run.zip)
