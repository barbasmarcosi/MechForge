# E023: SymPy Mechanics and PyDy, independent cross-check of the native dynamics

Status: EXECUTED. All 43 checks on the 13 E017 cases pass, including 4 held-out cases.

Tools:
- SymPy 1.14.0 (BSD-3-Clause), `sympy.physics.mechanics` (Kane's method).
- PyDy 0.9.4 (BSD-3-Clause), from the PyPI source distribution, SHA-256
  c09fe6c68715d7686cb10a9829a48366d2d06c3124a3f6ed0f30a65dfd6524ea. Installed with
  `pip install --no-deps packaging pydy==0.9.4` in the `core` and `cad` profiles. Its runtime
  imports are numpy, scipy, sympy and packaging. setuptools is only used by its Cython code
  generator, which is not used here. The source was read before installing: `setup.py` execs
  only `pydy/version.py`, and network or subprocess use is limited to `pydy/viz/server.py` and
  the Cython generator, which are not used.

Code: `mechforge/symbolic.py`, `mechforge/symbolic_examples.py`; tests: `tests/test_symbolic.py`.

    /home/claude/venvs/core/bin/python -m mechforge.symbolic_examples OUT

## What is independent

The native solver (`planar.py`, `forward.py`) uses absolute body coordinates, every joint as a
constraint row, and a numerical reduction to one degree of freedom. Here each example family is
written by hand in reduced coordinates:
- rotor and pendulum: the crank angle;
- four-bar: three absolute link angles with a 2-row loop closure;
- slider-crank: crank angle, rod angle and slider position with a 2-row closure;
- scotch yoke and geared yoke: the crank angle only, with yoke angle and slider position in closed form.

Kane's method in SymPy derives the equations, and the constraints are imposed with Lagrange
multipliers at evaluation. `planar.py` is not imported by the symbolic model; only masses,
inertias, anchors and loads are read from the same JSON.

## Checks and results

At every native sample (101 to 361 per case):

| Check | Limit | Worst value / limit |
|---|---|---|
| Native coordinates satisfy the symbolic loop closure | joints × 1e-11 × length scale | 0.50 |
| Dependent speeds vs native body velocities | 1e-10 | 0.0002 |
| Crank acceleration vs native forward dynamics | 1e-8 × max(1, peak α) | 0.000003 |
| Kinetic energy | 1e-10 × peak KE | 0.00001 |
| Driver torque at constant speed vs native inverse dynamics | 1e-8 × peak torque | 0.0000002 |
| PyDy trajectory (LSODA, rtol = atol = 1e-12) vs native RK4 at dt/10 | 1e-8 rad, 1e-7 rad/s | 0.005 (angle), 0.054 (rate) |

PyDy trajectories cover rotor, pendulum and geared yoke, the families with no loop closure.

The native RK4 at its own step differs from PyDy by 5.0e-7 rad and 6.3e-5 rad/s on the geared
yoke (1.6e-12 rad on the rotor, 4.6e-11 rad on the pendulum). That is the native integrator's
truncation error at dt = 1 ms: the native run at dt/10 agrees with PyDy to 4.9e-11 rad. It is
reported, not gated.

## Changes during development

Development runs, before this committed run, needed three corrections. Their raw outputs were
not kept; the numbers are as observed.

1. Eliminating dependent speeds inside `KanesMethod` (`u_dependent`) produced expressions that
   divide by sin(rod angle). They are 0/0 at the slider-crank's start pose. The NaN went
   unnoticed because Python's `max()` ignores it. Fixes: Kane's equations are now formed in all
   coordinates with multipliers at evaluation, and every running maximum treats a non-finite
   value as infinite, so it fails.
2. The first constraint limit, 1e-12 m, was below what the native solver guarantees (1e-11 per
   scaled row). The prescribed slider-crank showed a 1.98e-12 m loop residual. The limit is now
   derived from the native stopping rule: number of joints × 1e-11 × length scale.
3. The first PyDy gate compared with the native run at its own step and failed on the geared
   yoke (5.0e-7 rad against 1e-8). Refining the native step tenfold brought the difference to
   4.9e-11 rad, so the gap was the native integrator's error. The gate now compares with the
   refined native run, and the difference at the native step is reported.

No acceleration, energy or torque limit was changed.

## Limits

The symbolic models cover only these six example families. A new mechanism family needs its own
hand-written model. The instantaneous checks verify the equations of motion and inverse dynamics,
not the integrator.
