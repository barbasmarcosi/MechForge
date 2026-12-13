# E050 — exact stroke prefilter on the known E045 grid

2026-12-13 development replay. E045 solved 54 designs on this machine in
119.848 s search plus 5.439 s verification, all 52 rejections attributed to
stroke. Hypothesis: compile all designs, skip dynamics only on proven stroke
violations and retain the same 54 choices, same failed gates for this particular
grid, same two verified designs and same winner. Compare peak torque and mass
of both survivors within 1e-10 N m and 1e-12 kg respectively against the archive.
Retain original verification tolerances. Report elapsed time and actual solves.
The complete E045 run remains the source for the rejected designs' loads.
Differences in concurrent machine load preclude a controlled timing comparison.
