# Requirements-to-Machine v1

`requirements_to_machine` is a task of the versioned local runner. It supports one linear output
from a centered slider-crank or Scotch yoke, with up to two ideal transmission stages. A request
declares the allowed search space, up to four load cases, and the checks required for acceptance.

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

Case bounds may constrain stroke, peak slider speed and acceleration, peak absolute input torque,
and moving mass. Torque and acceleration limits use sampled extrema. The native search ranks
candidates by moving mass, peak torque and number of stages, then refines the best feasible options.
The best candidate passing native refinement is submitted to Chrono. If it fails a comparison,
the runner can try another finalist under the same tolerances and load cases. Every comparison
is retained. Backend absence, input errors and worker timeouts stop the independent search.

## Result and acceptance

The parent manifest hashes the original request, the complete candidate and stage log, the native
and Chrono child runs, and the package files. The package includes individual STEP solids, an
illustrative compound STEP, a JSON BOM, the mechanism graph and a Markdown report. Parts are
matched by identity between the STEP export, the BOM and the analysis graph. The CAD exporter
reimports the solids and checks counts and volumes.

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
