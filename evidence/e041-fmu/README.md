# E041: FMU export with OpenModelica, run with FMPy

Status: run once; model exchange passes every declared tolerance. Co-simulation (not gated) is far less accurate. The owner chose on 2026-12-13 to export the FMU with OpenModelica.

## What runs

- `export.mos`: OpenModelica 1.27.2 (env `mf-modelica`) exports the E033 models `Rotor` and
  `Pendulum` (`Rotor.mo`, copied unchanged from E033) as FMI 2.0 FMUs with both model exchange and
  co-simulation, built with the system gcc as in E033.
- `simulate_fmu.py`: FMPy 0.3.32 (venv `fmi`) runs each FMU for 0.2 s with output every 2 ms.
  Model exchange uses FMPy's CVode at relative tolerance 1e-10. Co-simulation uses the FMU's own
  solver at a 2 ms step.
- `compare.py`: compares with the closed form (rotor) and the native RK4 at dt/10 (pendulum).

## Pass criteria (declared before the run, same tolerances as E033)

Model exchange only: rotor ω within 1e-6 rad/s of the closed form; pendulum angle within 1e-5 rad,
ω within 1e-3 rad/s and motor work within 1e-6 J of the native solver, at every output time.
Co-simulation results are reported, not gated, because its solver and step are the exporter's
defaults, not chosen for accuracy.

## Results (`compare.out.json`)

Both FMUs exported without errors (`omc.log`). Each is FMI 2.0 with model exchange and
co-simulation, a Linux 64-bit binary and the generated C sources, about 1 MB.

| run | rotor ω | pendulum angle | pendulum ω | motor work | gate |
|---|---|---|---|---|---|
| model exchange (FMPy CVode) | 2.6e-10 rad/s | 1.7e-10 rad | 6.1e-9 rad/s | 9.7e-11 J | pass |
| co-simulation (FMU's own solver, 2 ms) | 1.4e-4 rad/s | 5.7e-3 rad | 7.9e-3 rad/s | 4.4e-4 J | reported |

The co-simulation numbers would fail every tolerance above. The FMU's built-in solver at the
exporter's defaults behaves like a fixed-step explicit method at 2 ms, so a co-simulation FMU from
OpenModelica needs its solver and step set on export before it can be trusted. That was not tried here.

Reproduce: copy `Rotor.mo` and `export.mos` to an empty folder, run `omc export.mos` there, copy the
two `.fmu` files here, then run `simulate_fmu.py` with the fmi venv and `compare.py` with the core one.

## Limits

The models are written by hand, not exported from a MechForge graph. This checks that an FMU from
OpenModelica runs in FMPy and reproduces known results; it is not a MechForge FMU exporter.
