# E051 — IR winner transfer to PyChrono (2026-12-13)

Development comparison. Transfer the E046 240-sample grid winner and E048
redesign through the IR compiler, preserving all masses, loads, poses,
rotary constraints, rpm and sample counts. Use the pre-existing E017
prescribed-speed tolerances and 100 HHT substeps unchanged. Require every
gated metric to pass including 0.001 N per revolute force component and
0.00001 N m drive torque. The initial unsolved reaction is excluded as in
E017. Check the slider joint is present in every compared row. Report any
failure. This checks shared ideal models, not the pressure proxy or hardware.
