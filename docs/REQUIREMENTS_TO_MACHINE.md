# Requirements-to-Machine v1

`requirements_to_machine` is a task of the versioned local runner. The `planar_reciprocating` family
supports one linear output from a centered slider-crank or Scotch yoke, with up to two ideal
transmission stages and four load cases. The `typed_planar` family searches branching architectures
with rotary, slider, yoke and rocker outputs under one simultaneous load case.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/requirements-to-machine.json --out build/machine-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/machine-replay
```

Use a fresh output directory. The configured Chrono profile runs every case against the same
geometry-derived mass model used for native inverse dynamics.

## Request

The outer request contains `schema_version: 1`, `task: "requirements_to_machine"` and an object `spec`.
See the [development example](../examples/requirements-to-machine.json) for a complete request.

| Field | Meaning |
|---|---|
| `family` | `planar_reciprocating` |
| `design.cases` | Case IDs, positive input rpm, declared COM wrenches on the slider as `[Fx N, Fy N, Mz N·m]`, and metric bounds |
| `design.samples` | Samples per output cycle. Native refinement and Chrono use twice that sampling for the selected candidate |
| `design.converters`, `radius_options_m`, `rod_options_m` | Permitted converter types and dimensional grid |
| `design.max_stages`, `stage_ratios` | Maximum chain depth and signed integer output/input speed factors |
| `design.geometry` | Geometry and density used to derive mass and planar inertia. Suffixes specify SI units |
| `required_checks` | Must include `chrono`. Additional unimplemented gates prevent acceptance |
| `chrono` | HHT settings, timeout in seconds and explicit absolute comparison tolerances for each metric |
| `max_independent_candidates` | Maximum number of ranked native finalists submitted to Chrono, from 1 to 8. The default is 1 |
| `load_balance` | Positive `force_n` and `moment_nm` residual tolerances for requests with the `load_transfer` check |
| `link_structure` | A rod body ID and load-case index, sourced elastic constants, two mesh levels, comparison tolerances and solver timeout. Requires `typed_planar`, `load_transfer` and `link_fem` |

Case bounds may constrain stroke, peak slider speed and acceleration, peak absolute input torque,
and moving mass. Torque and acceleration limits use sampled extrema. The native search ranks
candidates by moving mass, peak torque and number of stages, then refines the best feasible options.
The best candidate passing native refinement is submitted to Chrono. If it fails a comparison,
the runner can try another finalist under the same tolerances and load cases. Every comparison
is retained. Backend absence, input errors and worker timeouts stop the independent search.

### Typed planar request

Set `family` to `typed_planar`. The `design` uses the typed synthesis fields `requirement`, `grammar`,
`material`, `samples_per_output_cycle`, `verify_tolerances` and optional `max_candidates`. The
[mixed example](../examples/requirements-to-machine-typed.json) contains a signed rotary port, a
centered slider, a rocker and an inclined yoke with simultaneous loads. The design declares
homogeneous proxy density and section dimensions. The native solver and the closed-form check
evaluate the candidates, and Chrono compares the selected graph under the same case. Its force
gate covers revolute, prismatic and slot reactions. Rotary outputs are ports on existing bodies,
so they share the corresponding shaft's STEP part.

## Result and acceptance

The parent manifest hashes the original request, the complete candidate and stage log, the native
and Chrono child runs, and the package files. The package includes individual STEP solids, an
illustrative compound STEP, a JSON BOM, the mechanism graph and a Markdown report. Parts are
matched by identity between the STEP export, the BOM and the analysis graph. The exporter
reimports the individual and compound STEP solids and checks counts, centers, spatial extents,
mass and polar inertia. The typed family also compares the analytic mass model with the CAD
properties before export.

With `load_transfer` required, `load-transfer.json` records the simultaneous forces and moments
on each body at every sampled input angle in the selected run. Each record gives world-plane
application points in m, forces in N and free couples in N·m. Gravity, external COM loads,
ideal joint reactions, drive torque and inertia loads retain individual labels. The balance check
sums each body's forces and moments about its COM. The inverse-dynamics reference and selected
package share the same body IDs and poses. To move a world point to the body frame, first subtract
the sampled COM and then rotate by the negative body angle. Force components use that same rotation.
Structural boundary conditions, physical load distribution, material strength and FE results
remain outside this artifact's scope.

### Optional solid comparison

Add `link_fem` to `required_checks` to require a Gmsh and CalculiX comparison for one rectangular
rod on the verified typed design. The [structural request](../examples/requirements-to-machine-structural.json)
declares the body and case, material properties, mesh divisions and gates. The runner uses the
selected CAD STEP and verified dynamics from the same run and publishes the raw solver files
under `link-fem/`. A failed comparison, unavailable backend or pending load transfer prevents
machine acceptance. This verifies nominal axial stress at the center of the rectilinear proxy
for the governing sampled pose. Pin contact, local stress concentrations and fatigue remain open.

Use [the standalone request](../examples/typed-rod-fem.json) to reproduce the same analysis on
an archived verified machine. The ZIP must contain the original manifest at the root and all
of its hashed artifacts. The standalone request pins the SHA-256 of the complete archive.

| Status | Meaning |
|---|---|
| `verified` | Every declared gate passed within the family and the model assumptions |
| `failed` | The input was invalid or a required comparison failed |
| `infeasible` | All assessed candidates in the supplied grid failed the native constraints |
| `unsupported` | The family, field or required check lies outside the implemented contract |
| `insufficient_data` | A required value, configuration or tolerance was missing |
| `backend_unavailable` | A required local backend could not be located or imported |
| `numerical_failure` | A solver or geometry computation failed to establish the outcome |
| `budget_exhausted` | The candidate ceiling or a worker time budget was exceeded |
| `verification_pending` | A proposed design still has an unresolved mandatory check |

A result can contain a proposed design and a package with a status other than `verified`. Consumers
must use the status when deciding whether to accept a result. The scope of model verification is
prescribed-speed rigid-body dynamics. Strength, fatigue, physical assembly, rated components,
multiphysics and continuous clearance require further evidence.
