# E080 — Material identity through typed machine verification

The version-1 typed design accepts optional `component_materials` keyed by
physical component kind. Each record has a stable `id`, a positive
`density_kg_m3` and a `source`. Candidate components carry that record into
the compiled body. The analytic masses and inertias used by both dynamics
models use the declared body density. CAD remeasures its solids using the
same density. Packaging checks the mass, inertia and material declaration
against the graph before writing the BOM. Physical kinds without an override
continue using the existing global density with no attributed material identity.

When a rod has a material identity, the structural adapter requires the
elastic model's label to match that identifier and its density to match
the dynamic model. The source of the elastic coefficients can be supplied
separately. The material identity must also appear in the verified BOM.

| Development case | Geometry and dynamics | Structural verification |
|---|---|---|
| Rational branches with a linear converter | Six re-imported solids. Stage, rod and slider densities differ. Chrono and load transfer passed. | Gmsh and CalculiX passed the required two-mesh comparison for nominal rod midsection stress using the declared rod material. |
| Finite real-valued rotary transfer | Two re-imported solids with different motor and stage densities. Chrono and load transfer passed. | The request covers rotary dynamics and geometry. |

The densities and elastic coefficients are explicitly synthetic development
fixtures. The evidence covers propagation, numerical consistency and the
existing idealized solids and loads. Catalog qualification, production
materials, physical supports, tooth and pin contact, and fatigue remain open.
All 46 and 15 run artifacts respectively matched their manifest hashes.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
$env:MECHFORGE_PYTHON_CAD = (Resolve-Path build/cad/Scripts/python.exe).Path
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-material-branches.json --out build/e080-branches-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e080-branches-replay
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-material-rotary.json --out build/e080-rotary-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e080-rotary-replay
```

[Run summary](summary.json) · [Branch/structural run](machine-material-branches.zip) ·
[Rotary run](machine-material-rotary.zip)
