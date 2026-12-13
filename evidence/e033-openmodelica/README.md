# E033: OpenModelica on the E017 rotor and pendulum

Status: EXECUTED. Both models pass the declared tolerances. Probe only; not wired into a MechForge task.

Tool: OpenModelica 1.27.2 (omc, conda-forge `openmodelica` 1.27.2 build h215d8ca_2, license
OSMC-PL, GPL family) with OMPython 4.1.0, in the micromamba env `mf-modelica` (2.6 GB), pinned in
`environment-modelica.yml`. No Modelica Standard Library is used; the models are plain equations.

## What ran

`Rotor.mo` holds two models written for this probe: the E017 rotor (I·dω/dt = T − cω, closed form
ω = 4 − 3e^(−t/2)) and the E017 forward pendulum (1 kg at 0.1 m, I_com 0.02 kg·m², gravity −y,
motor torque 0.04 N·m, damping 0.01 N·m·s, ω0 = 1 rad/s), with the motor work integrated as a state.
`run.mos` simulates both with DASSL, tolerance 1e-10, output every 2 ms for 0.2 s (the E017 grid).

First attempt, kept as `omc.first-attempt.log`: omc generated C code but could not compile it,
because the conda package calls a conda C compiler that the env does not include. The script now
sets the system gcc 13.3 (`setCompiler("gcc")`); nothing else changed.

## Results (`compare.out.json`)

| model | compared with | max error | tolerance | gate |
|---|---|---|---|---|
| rotor | closed form | ω 6.0e-11 rad/s | 1e-6 | pass |
| pendulum | native RK4 at dt/10 (E017 reference) | angle 1.1e-10 rad, ω 4.7e-10 rad/s, work 2.0e-10 J | 1e-5, 1e-3, 1e-6 | pass |

The pendulum is written by hand from the MechForge graph, not translated automatically, so this
checks OpenModelica's solver on the same equations, not a MechForge-to-Modelica exporter.

## FMU

OpenModelica can export a model as an FMU (`buildModelFMU`), which FMPy could then run. I did not
do it: building FMUs from source was refused once in this work, and I left the decision to the
owner. Update: the owner chose OpenModelica export; see evidence/e041-fmu.

## Files

`Rotor.mo`, `run.mos`, `omc.log`, `Rotor_res.csv`, `Pendulum_res.csv`, `compare.py` (core
interpreter, `PYTHONPATH=.`), `compare.out.json`. Reproduce: copy `Rotor.mo` and `run.mos` to an
empty folder and run `omc run.mos` there; generated C files and binaries stay in that folder.
