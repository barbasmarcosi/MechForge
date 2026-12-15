# E082 — Typed spindle with paired coaxial sleeves

The typed synthesis accepts spindle profiles by rotary component kind
(`motor` or `gear_stage`). The profile declares the journal radius and length,
sleeve section and material, nominal radial gap and minimum radial gap.
Lengths are in metres. The selected rotor becomes a homogeneous solid with a
shoulder and two symmetric journals. Its analytical mass and axial inertia
include both journals before dynamics. CAD independently measures the same
solid, and the machine checks graph, STEP and BOM agreement.

The required `rotary_supports` stage uses the fixed revolute and packaged
spindle STEP to place two plain sleeves. It checks the coaxial cylindrical
surfaces and axial end margins after STEP re-import. The rigid spindle is
axisymmetric, so the nominal gap is independent of angle. Direct CAD
distances cross-check the radial gap, with 0.010 µm deducted for readback.
The load output splits the transferred planar radial reaction equally
at the two symmetric sleeve stations. The new mounted bearings are locally
materialized; the model still uses an ideal revolute.

| Development case | Supported body | Radial gap lower bound | Required gap | Machine result |
|---|---|---:|---:|---|
| Slider-crank with physical guide and spindle | Motor | 44.99 µm | 35 µm | Verified |
| Finite-horizon rotary transmission | Transmission stage | 29.99 µm | 20 µm | Verified |
| Reduced sleeve bore | Transmission stage | 11.99 µm | 20 µm | Failed |

All three retain their input, geometry, native/Chrono comparison and
sampled joint loads. The archives have 27, 20 and 20 verified artifacts.
The sleeve material is a development declaration. Running fit under load,
friction, service life, actual mounting and transmission teeth are outside
these checks.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-spindle-slider.json --out build/e082-slider-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e082-slider-replay
```

[Run summary](summary.json) · [Slider and spindle archive](slider.zip) ·
[Rotary archive](rotary.zip) · [Rejected sleeve archive](rejected.zip)
