# E047 — constrained rod refinement protocol, 2026-12-13

Development only. Use the E046 request unmodified as the discrete reference,
then minimize moving mass by varying rod length between the extreme grid values
on the winning branch. Use SciPy COBYLA with normalized length, start at the
winner, initial radius 0.25, final radius 1e-4, 24 function evaluations maximum.
Retain all trials and solver termination status. Restrict this experiment to
one centered slider. Stroke and frequency are invariant along this coordinate.
Pressure and torque constraints use the exact request thresholds.

Re-evaluate the best verified feasible trial at twice the sample count with
unchanged E046 hard limits and error tolerances. A failed refinement rejects
the proposal. Require lower mass than the exhaustive winner for an improvement.
Record nonconvergence separately even if a useful design is found. Repeat with
an infeasible torque ceiling of 0.01 N m to check stopping on an empty grid.
