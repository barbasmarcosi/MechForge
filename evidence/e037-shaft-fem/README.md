# E037: solid FEM of the E028 driven shaft under the assembly's gear load

The E020 exit asks for an assembly-derived load case after the closed-form benchmarks of E019.
This run takes the load straight from the E028 pipeline (`evidence/e028-transmission/run2/1_stage`,
SHA-256 in `summary.json`): the factored mesh force on the driven gear (105.56 N tangential, 38.42 N
radial, vector sum 112.33 N) at mid-span of the 30 mm bearing span, on the 5 mm solid shaft the stage
screen chose. E = 200 GPa and nu = 0.3 are the assumed constants of the E028 requirements.

Model: CadQuery cylinder, cut by Gmsh at x = 15 mm so that the load can act on that cross-section;
quadratic tetrahedra; CalculiX 2.24; the bearings are ideal simple supports on the end faces. Only
bending is solved; the shaft torque is not applied (torsion was verified in E019).

Declared before running (commit e546744, same values as E019): deflection and bending stress at
x = L/4 within 2 % of the Timoshenko beam closed form, equilibrium to 1e-6, less than 0.5 % change
between the two finest meshes. The deflection under the load is reported, not gated.

## Result

All gated checks pass (`run/`, verifies valid).

| quantity at the finest mesh (5393 tets) | FEM | Timoshenko | error |
|---|---|---|---|
| deflection at x = L/4 | 7.378 µm | 7.395 µm | 0.23 % |
| bending stress at x = L/4, top fibre | -34.45 MPa | -34.33 MPa | 0.37 % |
| deflection under the load (not gated) | 10.90 µm | 10.93 µm | 0.24 % |

Equilibrium error 2.6e-7 of the load. Change over the last refinement 0.06 % (deflection) and
0.24 % (stress).

What this says about the E028 screen: `mechforge/shaft.py` is Euler-Bernoulli and gives 10.30 µm
under the load, 5.5 % less than the FEM, because a 5 mm shaft over 30 mm (L/d 6) has a shear
deflection term the screen leaves out. The screen's 20 µm limit is still met with the FEM value.
The bending moment and support loads used by the screen are statics and agree with the FEM reactions.

## Files

- `run_e037.py`: builds the request from the E028 stage result and runs it.
- `run/`: request, result, manifest, STEP, meshes and CalculiX input/output for three meshes.
- `run.first-attempt/`: the first run, which stopped in the worker before meshing: after the cut,
  the OCC boxes of the end faces are padded by the shape tolerance (1e-7 m) and no longer matched the
  plane test. The worker now judges plane membership on the mesh nodes. No results were produced.
- `summary.json`: the comparison above and the shaft-screen numbers.

## Limits

Ideal simple supports (no bearing stiffness, play or housing), load spread over one cross-section
(no gear hub, key or press fit), no torsion in this run, no stress concentration, no fatigue, assumed
material constants. The result checks the solver chain and the screen's beam assumptions on a real
pipeline load; it is not a strength or life rating of the shaft. The `limitations` text in the run
still says stresses are compared at mid-span; for this case they are compared at x = L/4.
