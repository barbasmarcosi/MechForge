# E017 Chrono evidence (work in progress)

`first-run-summary.json`: first execution of all 13 `chrono_dynamics` cases (PyChrono 10.0.0,
projectchrono conda channel, Python 3.12.16) with the tolerance rule in `mechforge/chrono_examples.py`.
10 passed, 3 failed: forward_pendulum (acceleration), heldout_forward_slider_crank_braking
(acceleration), heldout_forward_loaded_fourbar (work, energy residual). Failures are kept as evidence.

Diagnosed cause of the acceleration failures: Chrono's `DoAssembly(ACCELERATION)` returns
initial accelerations without velocity-dependent terms (pendulum: no centripetal term) and
perturbs velocities by a*1e-6, so HHT starts from inconsistent accelerations. The adapter is
being changed to a short implicit probe step; results will be re-run and recorded next to this file.
