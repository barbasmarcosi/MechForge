# E052 — mixed branched output types, development case

2026-12-13. Use examples/ir-mixed.json. Two branches, direct centered slider
and a geared Scotch yoke with an oblique guide, rectangular through slot
and zero lateral clearance. Test the four radius combinations. Require a
verified mixed winner and explicit rejection when the slot cannot contain
the pin sweep. Preserve all input limits and the E046 pose, torque and
pin force comparisons. If successful use E017 prescribed-speed tolerances
as in E051. No impact, backlash, surface wear or physical assembly model.

Additional post-run diagnostic, declared before calculating slot errors.
Compare all 240 non-initial Chrono reaction vectors with the IR multipliers
using the same 0.001 N component tolerance for the slot as for revolutes.
The initial E017 comparison does not include this slot metric. The slot acts
on the yoke (joint a), so negate the worker force on the crank (joint b).
Also repeat the native search with the analytical yoke peak at dead centres.
