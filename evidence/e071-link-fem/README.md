# E071 — Solid FEM of two archived machine links

`link_fem` starts with the verified E070 machine archive. It matches the rod's STEP by body ID
and checks the archive and artifact hashes. For each rod, it ranks the 145 sampled poses by
nominal axial stress at the midsection and sends the governing sampled pose to Gmsh and CalculiX.

The end tractions carry the simultaneous pin reactions. A consistent affine volume load distributes
gravity and translational, angular and centripetal inertia over the rod. Three point constraints
remove the six rigid-body degrees of freedom. Their reactions are checked separately. The material
uses reported density and elastic constants for 6061-T6 as a development input.
[Kim and Kim, Table 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC7795324/)

| Body | Selected sample | Tetrahedra, coarse / fine | Reference edge stresses | Fine FEM edge stresses | Max normalized error | Last refinement change |
|---|---:|---:|---:|---:|---:|---:|
| `rod_a` | 113 | 5,077 / 16,137 | 53.667 / 32.269 kPa | 53.673 / 32.262 kPa | 0.01324% | 0.01610% |
| `rod_rocker` | 22 | 5,031 / 15,965 | 29.399 / 18.766 kPa | 29.402 / 18.763 kPa | 0.01195% | 0.01457% |

The error uses the larger absolute reference edge stress as its scale. Both tests passed the
5% comparison and 2% refinement gates fixed in the requests, along with the net force, moment
and rigid-motion reaction checks. These comparisons cover the nominal central section of two
homogeneous rectangular proxies. Joint contact, local stress at actual pin holes, buckling,
fatigue and manufacturing acceptance remain open.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/typed-rod-fem.json --out build/typed-rod-replay
build/cad/Scripts/python.exe -m mechforge.run execute evidence/e071-link-fem/rod_rocker-request.json --out build/typed-rocker-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/typed-rod-replay
```

[Summary](summary.json) · [Slider link raw files](rod_a.zip) · [Rocker link raw files](rod_rocker.zip)
