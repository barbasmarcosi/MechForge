# E046 — sampled slider-pin screen, development protocol (2026-12-13)

Use examples/ir-pin.json unchanged. These are synthetic requirements, including
the assumed pressure ceiling. Hypothesis: in eight combinations of radius and rod
length each of stroke, motor torque and nominal rod-eye projected pressure will
individually exclude at least one otherwise acceptable design. Require at least
one survivor. Enumerate all eight, preserve every rejection. Check every survivor
at all 120 phases against closed-form geometry (1e-9 m or rad), energy torque
(1e-8 N m) and a separate free-body solution (1e-7 N Euclidean force error).
Both solutions must satisfy the hard limits. Repeat with 240 phases and require
the same pass set. No random sampling. This is a development case outside E026.
