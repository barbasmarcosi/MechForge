# E081 — Rail materialization for centered prismatic outputs

The typed Requirements-to-Machine flow accepts a required `linear_guides`
check and one declaration per selected slider or yoke. Each declaration
supplies rail section, side gap, required minimum gap, end margin, load
station span and a material record. Lengths are in metres. The recipe uses
the centered, ground-mounted prismatic joint to identify the moving body
and define the local frame. It uses the packaged moving STEP, calculates
the rail length from the analytical stroke and re-imports the two rail
parts and the local three-solid assembly.

The continuous nominal clearance comes from separating planes of the
re-imported geometry. Along the declared motion the planes stay parallel
and the block stays between the ends of both rails. The proof deducts
0.010 µm for numerical readback allowance. Direct CAD distances at the
initial pose and travel endpoints cross-check the plane relation.

| Development case | Verified travel | Nominal gap lower bound | Required gap | Machine result |
|---|---:|---:|---:|---|
| Centered rod-driven slider | 40 mm | 79.99 µm | 60 µm | Verified |
| Slotted yoke inclined 0.4 rad | 20 mm | 119.99 µm | 90 µm | Verified |
| Slider with reduced rail spacing | 40 mm | 39.99 µm | 60 µm | Failed |

For each of the 73 dynamics samples, the result carries two equivalent
normal forces at configurable longitudinal stations. Their sum and moment
recover the ideal prismatic reaction. Each force maps to the facing rail
that can supply its direction. The treated loads are model-derived and
provide load introduction coordinates for further analysis. The proof
leaves physical contact, deformation, loaded clearance, fixings and
cross-subassembly collisions unresolved. The rail density is a declared
development input. Fixed parts and their material records are listed in
the local guide result.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-linear-guide-slider.json --out build/e081-slider-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e081-slider-replay
```

[Run summary](summary.json) · [Slider archive](slider.zip) ·
[Yoke archive](yoke.zip) · [Rejected layout archive](rejected.zip)
