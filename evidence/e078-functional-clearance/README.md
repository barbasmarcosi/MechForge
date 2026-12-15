# E078 — Functional clearance from bounded load response

`functional_clearance` is a versioned local run task for two stable feature
identifiers in a shared Cartesian frame. Inputs are in metres and radians.
For each load case, the request names the load and response sources, the two
feature envelopes and any additional relative uncertainty. Each feature gives
its datum translation, maximum rotation angle, maximum radius about its datum,
and bounds for the displacement due to deformation and dimensional tolerance.
The load and response sources describe the scope of those declarations. External
solvers or measurements must establish the envelopes and their provenance.

A separating normal selects a signed projection of the relative translation.
This mode requires a nominal projection gap that separates the full feature
pair along the declared unit normal. With no separating normal, the task
subtracts the norm of the relative translation from a nominal Euclidean gap.
Both modes deduct each rotational bound `2 r sin(θ/2)` and the declared
deformation, tolerance and uncertainty allowances. Common translations cancel.
The bounds apply over the entire declared load case if the input envelopes
hold throughout it. A lower bound below the threshold leaves the check
unresolved. Unknown inputs are explicit nulls and suppress the computed bound.

| Scope | Declared input | Result |
|---|---|---|
| E076 gear mesh at 13.520 mm center distance | 12.852 µm nominal lower bound and traced analytical mesh loads. Coupled gear poses, support response, surface deformations and installed errors are missing. | Insufficient data. No loaded clearance bound emitted. |
| Analytical guide fixture, operating envelope | 60 µm nominal projected gap, relative y displacement −10 µm, plate radius 5 mm, tilt 1 mrad, and 9 µm of deformation, tolerance and uncertainty combined. | 36.000 µm lower bound, above the declared 30 µm minimum. |
| Same guide fixture, second envelope | Relative y displacement −35 µm, with the remaining stated inputs unchanged. | 11.000 µm lower bound. The 30 µm criterion stays unresolved. |

The focused guide test independently computes the lowest edge of a plate
rotated about its datum using `r sin(θ)`. The triangle-inequality bound falls
below that exact projected result. The separate distance test exercises an
unconstrained relative translation. The guide is a constructed development
fixture. The E076 record preserves the missing physical inputs without
substituting the earlier 1 µm sensitivity allowance for a loaded response.
Integration with Requirements-to-Machine still needs a link from paired
features to materialized surfaces and load-response results on the same datum.

```powershell
build/cad/Scripts/python.exe -m mechforge.run execute examples/clearance-gear-under-load.json --out build/e078-gear-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e078-gear-replay
build/cad/Scripts/python.exe -m mechforge.run execute examples/clearance-guide-envelope.json --out build/e078-guide-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e078-guide-replay
```

[Gear reference result](clearance-gear-under-load/result.json) ·
[Guide fixture result](clearance-guide-envelope/result.json)
