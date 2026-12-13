# E026 — MuJoCo 4.1.0 against the native planar solver

Probe, not wired into a MechForge task. MuJoCo has its own venv (`requirements-mujoco.txt`,
Python 3.13, 173 MB; MuJoCo is Apache-2.0).

- `mujoco_planar.py` (MuJoCo interpreter, `-I`) builds an MJCF model from a revolute-only MechForge
  mechanism: slide-x, slide-y and hinge-z at each body's centre of mass, and one `connect` equality per
  revolute joint. Motor torque and viscous damping act on the driver hinge; RK4 with fixed substeps.
- `compare.py` (core interpreter, run from the repo root with `PYTHONPATH=.`) runs it on the E017
  cases `forward_pendulum` and `forward_fourbar` and compares with the native solver at dt/10, using the
  E017 tolerances fixed before this run: angle 1e-5 rad, angular velocity 1e-3 rad/s, position 1e-6 m,
  constraint violation 1e-9 m. Output: `compare.out.json`.

Two constraint settings, both stated before the run: MuJoCo's default `solref` with 10 substeps per
1 ms sample, and a stiff `solref` (time constant 2e-4 s, damping ratio 1) with 100 substeps.

| case | setting | angle error (rad) | ω error (rad/s) | position error (m) | constraint violation (m) | gate |
|---|---|---|---|---|---|---|
| pendulum | default | 6.3e-4 | 1.2e-2 | 1.5e-4 | 2.1e-4 | fails all |
| pendulum | stiff | 7.6e-8 | 2.9e-7 | 1.8e-8 | 2.5e-8 | states pass, constraint fails |
| four-bar | default | 3.9e-2 | 1.7 | 2.3e-3 | 8.4e-4 | fails all |
| four-bar | stiff | 5.3e-5 | 1.9e-2 | 7.0e-7 | 4.3e-7 | position passes; angle, ω, constraint fail |

MuJoCo treats every constraint as soft (a spring-damper set by `solref`/`solimp`), so joints open
slightly under load. That is by design and suits contact-rich robotics, but it does not meet the
exact-joint tolerances that Chrono, SymPy and PyDy meet in E017 and E023. I did not tune the
solver further to pass the gate. Status: EXECUTED, not externally verified for closed-loop
mechanisms.

First run, kept for the record: the four-bar was off by 0.7 rad because MJCF reads `euler` and
the hinge `ref` in degrees by default; the probe now sets `<compiler angle="radian"/>`. The pendulum
starts at angle 0 and was unaffected.

Follow-up: E032 (`evidence/e032-mujoco-tree`) builds the mechanism in minimal coordinates with one loop-closure constraint and passes the gates with a declared stiff closure setting.
