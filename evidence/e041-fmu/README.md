# E041: FMU export with OpenModelica, run with FMPy

Status: declared, not yet run. The owner chose on 2026-12-13 to export the FMU with OpenModelica.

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

## Limits

The models are written by hand, not exported from a MechForge graph. This checks that an FMU from
OpenModelica runs in FMPy and reproduces known results; it is not a MechForge FMU exporter.
