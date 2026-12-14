# E073 — Driven shaft shoulders and removable spacers

The [request](../../examples/stepped-shaft.json) pins the accepted E053 report and its original
transmission source runs. The driven shaft STEP uses a 39 mm length, 30 mm bearing span, Ø5 mm
nominal journals, Ø4.9 mm relief sections and a Ø6 mm gear shoulder. The replaceable spacers
retain a Ø5.1 mm bore. The model retains the original gear and bearing positions.

| Variant | Minimum measured contact area | Nominal result |
|---|---:|---|
| Ø6.2 mm spacers, one shoulder | 5.561 mm² | Both ring interfaces fail the declared 6 mm² gate |
| Ø6.4 mm spacers, two shoulders | 7.540 mm² | Both shaft ends obstruct gear insertion |
| Ø6.4 mm spacers, one shoulder | 7.540 mm² | Passes nominal geometry and isolated-shaft insertion checks |

The accepted pose has zero measured common volume across the 180 pairs involving new solids.
The assembly STEP re-imports all 62 solids. The shaft's cylindrical surfaces and the DXF
outline and dimensions match the zone schedule. For the archived mesh load at the retained
supports, the circular-section beam screen returns 73.94 MPa peak nominal von Mises stress
and 9.82 µm peak deflection. The conservative uniform Ø4.9 mm comparison gives 78.56 MPa and
10.59 µm. These are nominal values for ideal simple supports, with no shoulder concentration factor.

The isolated nominal sequence puts the gear on from the lower end, followed by the lower spacer
and bearing. The upper spacer and bearing approach from the upper end. The full transmission's
installation sequence and axial retainers remain open. The candidate records the inherited fit
callouts. A Ø5.000 mm gear bore would have a −0.009 mm diametral margin at the Ø5.009 mm k6
journal upper limit. Actual bore tolerances and the installation process are needed to qualify
assembly under tolerances.

```powershell
build/cad/Scripts/python.exe -m mechforge.run execute examples/stepped-shaft.json --out build/shaft-profile-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/shaft-profile-replay
```

[All candidates and stage STEP files](run.zip) · [Summary](summary.json) ·
[Shaft STEP](shaft.step) · [Shaft DXF](shaft.dxf) · [Lower spacer](lower_spacer.step) ·
[Upper spacer](upper_spacer.step)
