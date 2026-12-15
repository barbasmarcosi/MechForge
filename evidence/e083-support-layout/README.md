# E083 — Common-frame verification for materialized support groups

The `support_layout` gate accepts a declared axial offset, in metres, for each
selected support body. It imports the verified guide and spindle components
into a common frame based on the typed joint origins. It exports and re-imports
a combined STEP, verifies solid count, placement and volume, and records the
source STEP hash and placement of every solid.

The checker compares every pair from distinct support groups. Fixed sleeves,
rails and axisymmetric spindles retain their occupied volume. A translating
body uses an enclosing swept box over its analytical travel. A clearance
bound then holds throughout the declared motion when the enclosure clears.
The direct assembled-pose distance and measured intersection identify
confirmed initial failures. An inconclusive envelope keeps the check pending
even when the initial pose clears.

| Development case | Cross-group pairs | Continuous minimum lower bound | Outcome |
|---|---:|---:|---|
| Slider guide displaced axially by 20 mm | 9 | 3.99999 mm | Verified |
| Inclined yoke guide displaced axially by 24 mm | 9 | 7.99999 mm | Verified |
| Compact slider guide coplanar with the spindle | 9 | 0 mm | Failed |

Every case requires 1 mm. Both local support gates pass in the rejected case,
but the second rail and the spindle intersect by 124.350 mm³ at the initial
pose. This blocks machine acceptance and the record retains the combined STEP.
The compact accepted slider also illustrates the difference between sampled
pose and continuous clearance. Its critical pair starts at 21.260 mm and
has a 3.99999 mm bound across the travel.

This evidence covers six materialized solids per case. Other machine parts,
mounting hardware, loaded deflection and installation paths remain open.
The run archives retain all 29, 28 and 29 hashed artifacts respectively.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-support-layout-slider.json --out build/e083-slider-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e083-slider-replay
```

[Pairwise results](summary.json) · [Slider archive](slider.zip) ·
[Yoke archive](yoke.zip) · [Coplanar interference archive](rejected.zip)
