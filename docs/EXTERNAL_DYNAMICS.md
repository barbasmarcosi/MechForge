# E017 — External numerical dynamics: first vertical slice

## Implemented and executed

Optional SciPy 1.17.0 backend, using full planar Cartesian generalized coordinates and acceleration-level constraints. Native E011 uses a reduced one-DOF coordinate and fixed-step RK4. The new backend removes the prescribed driver constraint, applies torque and damping directly to its rotational coordinate, solves the mass/constraint Schur complement using scipy.linalg.solve, and integrates positions, velocities and motor work with scipy.integrate.solve_ivp (DOP853). It shares the E008 geometry, Jacobian, constraint bias and initial velocity calculation; this is an external numerical and alternate dynamics-formulation cross-check, not an independently modeled physical simulation.

SI inputs follow the existing forward_graph request. The outer request requires explicit positive tolerances for ten comparisons, plus bounded rtol/atol. Maximum 500 time steps, 25,000 derivative evaluations, maximum integration step equal to native dt. Compare absolute position/angle, velocity/angular velocity, acceleration/angular acceleration, motor work, scaled constraint position/velocity drift and energy residual at all sampled times. No projection is used to hide constraint drift. Raw reference and external trajectories are preserved in result.json; the existing manifest hashes source and artifacts. A failed comparison returns comparison_failed, not a candidate or accepted design. Solver errors are reported by the existing CLI error path; use its stderr and retain the request separately on failure.

## Reproduce

```sh
python -m pip install -r requirements-external.txt
python -m mechforge.run execute examples/external-dynamics.json --out build/e017-yoke
python -m mechforge.run verify build/e017-yoke
python -m unittest discover -s tests -p test_external.py -v
python -c "import json; from mechforge.external import probe; print(json.dumps(probe(),indent=2))"
```

The optional requirements pin the versions exercised locally; a fresh install was not executed in the blocked network environment. Package presence alone does not establish compatibility or execution.

## Actual local evidence

Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, single-threaded OpenBLAS. GitHub clone failed DNS; the exact planar.py and forward.py blobs were retrieved through the GitHub connector, reconstructed locally and verified against their blob SHAs (04897c9738f48bc0f6085a4d7492a98f328fcc82 and b593e1b76e82796a0dae46599c4b561965c260c7). New module, tests and modified run.py blob hashes were verified against the local tested files. This is a targeted subset, not a full historical checkout.

Three comparisons passed their specified tolerances (100 steps each):

| case | max position error (m) | max angle error (rad) | max angular velocity error (rad/s) | max angular acceleration error (rad/s²) | external energy residual (J) | derivative evaluations |
|---|---:|---:|---:|---:|---:|---:|
| damped rotor, 0.2 s | 0 | 4.36e-15 | 3.11e-15 | 1.78e-15 | 1.47e-17 | 1502 |
| loaded pendulum, 0.2 s | 3.48e-12 | 3.80e-11 | 4.89e-10 | 6.67e-10 | 4.54e-16 | 1502 |
| geared yoke, 0.1 s | 9.71e-9 | 1.01e-6 | 1.26e-4 | 3.10e-2 | 1.75e-13 | 1517 |

The geared yoke uses the existing E008 geometry, ideal -2 ratio, 15 N slider load, 0.2 N*m input torque, 0.01 N*m*s/rad damping, 1 rad/s initial input speed. Max constraint position drift 8.80e-14 scaled; max constraint velocity drift 2.00e-12 scaled/s; max work difference 5.58e-7 J. Its acceleration tolerance was 0.05 rad/s² and position tolerance 1e-5 m, declared in the test before running. Numerical integration agreement is not a substitute for geometry/contact/actuator validation.

Seven focused tests passed in the final run (4.200 s): rotor closed form, pendulum initial acceleration, geared-yoke trajectory, failed tolerance gate, missing tolerance rejection, module probe distinction, auditable pass/fail manifests and artifact integrity. No full historical suite was executed. No CI added, no paid services.

## Tool feasibility and blockers

- SciPy: integrated and exercised on three models.
- CadQuery 2.8.0, SymPy 1.14.0: module found; not new integrations here.
- PyChrono, Pint, CQ Gears, CQ Warehouse, Gmsh, python-fcl: module not found locally. No execution or compatibility claim.
- No conda executable; GitHub DNS failure prevents normal checkout/dependency retrieval. Official [PyChrono instructions](https://api.projectchrono.org/pychrono_installation.html) recommend a dedicated conda environment. Do not install the unrelated PyPI package named chrono.
- Project license remains undecided; do not vendor skills or external code before license/compatibility review. The first slice imports installed SciPy only. See [SciPy solve_ivp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html).

## Remaining E017 and E018 work

E017 is partially complete. Still open: external independently modeled PyChrono comparison, typed multi-backend capability/IR abstraction beyond this adapter, isolated failure evidence, optional unit conversion, scoped skill audit, and frozen external benchmark protocol. No new dependencies forced on the core. E018 component-library compatibility remains blocked by missing packages; do not claim a gear/bearing integration on the basis of CadQuery alone.

## PyChrono (2026-12-13)
PyChrono 10.0.0 now runs in the `dynamics` profile through `mechforge/workers/chrono_planar.py` (task `chrono_dynamics`). 12 of 13 cases pass against the native solvers; the held-out loaded four-bar fails work and energy. Details, including the failed first run, in evidence/e017-chrono/README.md. A MuJoCo probe on the same cases fails its constraint gates (evidence/e026-mujoco).

## Substep self-convergence policy (E030)

Forward `chrono_dynamics` requests may add
`"substep_policy": {"kind": "self_convergence", "safety": s, "max_substeps": n}`. Chrono then runs at
the declared substeps k and at 2k; the Richardson estimate |x(2k) − x(k)|/3 of position, angle,
velocity, angular velocity and motor work, and Chrono's own energy balance, must each be at most
s × its tolerance, or the substeps double (up to n ≤ 500). The finer run of the last pair is compared
with the native reference under the unchanged tolerances. The native reference never enters the
choice. The estimate is not a bound: in E030 it underestimated one case 12x and the case still
passed. `summary.substep_policy` records every pair. See evidence/e030-chrono-convergence.
