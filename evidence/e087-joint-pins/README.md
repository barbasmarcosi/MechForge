# E087 — Moving revolute pins and bore clearance

The optional `assembly_clearance.pin_joints` field identifies a directed
moving revolute joint by its typed body names. Each declaration provides the
pin, bore and boss radii, axial projection, radial tolerance allowances,
relative alignment allowance, minimum clearance and a whole-travel surface
deviation for the pin. Lengths are in metres. The input source must describe
the assumptions for the detailed joint, including relative alignment along
the full engagement of both bores.

The recipe takes the pin axis from the assembled joint anchors. It fuses a
boss into each plate, drills both bores and extends the pin across the two
plates. Each detail re-imports as one STEP solid. After all requested cuts,
the code checks each complete cylindrical wall, measures nominal overlap and subtracts the declared radial
tolerances and alignment allowance from the measured radial gap. The general
assembly gap still applies between that pin and the remaining hardware.

| Case | Complete STEP | Minimum pin fit | Minimum clearance of other prohibited pairs | Result |
|---|---:|---:|---:|---|
| Crank-to-rod pin | 9 solids | 32.99 µm | 2.950 mm | Verified |
| Rod-to-slider pin | 9 solids | 32.99 µm | 3.350 mm | Verified |
| Undersized crank and rod bores | 9 solids | −67.01 µm | 2.950 mm | Failed. Each bore intersects the pin by 1.861 mm³ |

The required radial fit is 25 µm. All 36 pairs remain in each report,
including the verified local contacts. Each ZIP retains 37 artifacts, the
three detail STEP files, the full assembly STEP and the immutable inputs.
The detailed geometry follows the original rigid-body solve. Results are
conditional on the fixture deviation bounds. Pin retention, lubrication,
strength and feedback into body inertias remain open. The current recipe
supports moving planar revolute joints. Slot hardware has a separate
kinematic and geometric contract.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-joint-pin-crank.json --out build/e087-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e087-replay
```

[Fit and clearance results](summary.json) · [Crank pin](crank.zip) ·
[Slider pin](slider.zip) · [Interference witness](interference.zip)
