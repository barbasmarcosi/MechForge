# E017 Chrono evidence

Backend: PyChrono 10.0.0 (conda channel `projectchrono`, build `py312h98ab86c_1198`), Python 3.12.16,
run in its own process (`mechforge/workers/chrono_planar.py`) from the `dynamics` profile.
Reference: MechForge native solvers (`forward.simulate` RK4 refined 10x; `planar.Mechanism.simulate`).
Tolerance rule: fixed in `mechforge/chrono_examples.py` before any held-out case was run; not changed since.

## Runs, in order (failures are kept)

| File | Adapter state | Passed | Failed |
|---|---|---|---|
| `first-run-summary.json` | `DoAssembly(ACCELERATION)` initial accelerations | 10/13 | forward_pendulum (acceleration), heldout slider-crank braking (acceleration), heldout loaded fourbar (work, energy) |
| `second-run-summary.json` | consistent initial accelerations from the native solver | 12/13 | heldout loaded fourbar (work, energy) |
| `run-summary.json` + `runs/` | same as second run, version now recorded from conda metadata | 12/13 | heldout loaded fourbar (work, energy) |

`runs/<case>/` holds request, result (all trajectories of both backends, discrepancies, worker
hashes) and manifest; `python -m mechforge.run verify runs/<case>` checks every hash.

Diagnosis of the first run: Chrono's `DoAssembly(ACCELERATION)` omits velocity-dependent terms
(no centripetal acceleration on the pendulum) and perturbs velocities by about a*1e-6, so HHT
started from inconsistent accelerations. The adapter now receives the native consistent
accelerations at t=0 as a shared initial condition; row 0 accelerations (and row 0 torque and
reactions in prescribed mode) are therefore excluded from the gate and reported separately.

## Open failure: heldout_forward_loaded_fourbar (follow-up in E030)

At the fixed configuration (100 HHT substeps per 1 ms sample) motor work differs by 1.14e-6 J and
the energy residual by 2.43e-6 J against a 1e-6 J tolerance. The case still fails at that
configuration. `heldout-loaded-fourbar-substep-study.json` (script next to it) reruns only this
case with more substeps:

| substeps | work error J | energy residual J | angle error rad |
|---|---|---|---|
| 50 | 4.57e-6 | 9.71e-6 | 1.04e-5 |
| 100 | 1.14e-6 | 2.43e-6 | 2.60e-6 |
| 200 | 2.85e-7 | 6.07e-7 | 6.56e-7 |
| 400 | 7.04e-8 | 1.51e-7 | 1.70e-7 |

Each halving of the substep divides the error by about 4, i.e. second-order convergence toward
the native reference. This supports discretization error of the Chrono HHT integration rather
than a modelling difference, but the configuration used for the gate was not changed after the
fact, so the case is recorded as failed.

## Limitations

Planar models only (Chrono bodies are 3D with planar mates); revolute, prismatic, point-on-line
and ideal gear (`ChShaftsGear` with 1e-12 kg m^2 shaft inertia) joints; constant torques,
viscous motor damping and constant wrenches; no contact, friction, compliance or backlash.
Sampling at 1 ms is not a bound on behaviour between samples.

## Follow-up

E030 (`evidence/e030-chrono-convergence`) adds a substep self-convergence policy declared before
new held-out cases ran. With it this case passes at 400 substeps and the four new held-out cases
pass at 200. The E017 result above stays as recorded.
