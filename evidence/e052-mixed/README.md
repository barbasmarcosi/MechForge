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

## Results

At d0a88e6 two of four choices could not accommodate the pin sweep. One
missed slider stroke. The sole verified combination delivered 30 mm and
20 mm strokes at 60 and 120 cycles/min with 0.200821 N m sampled peak drive
torque. Native search plus verification took 1.82 s. PyChrono passed all nine
E017 metrics in 30.96 s. Compare the original `search` and the 9c1cee0
`exact` rerun. The analytical peak raises nominal yoke pressure from
173287.063 to 173287.297 Pa. The winner and exported Chrono request agree.

The separate [force comparison](force-checks.json) passed for both output
types. Maximum component differences were 1.19e-7 N or less on the rod
and 1.08e-8 N or less on the slot. This diagnostic covers the prescribed
ideal joint reactions and shares mass assumptions with both solvers.

```sh
python -m mechforge.run execute examples/ir-mixed.json --out build/mixed
python -m mechforge.ir_chrono build/mixed build/mixed-chrono.json
python -m mechforge.run execute build/mixed-chrono.json --out build/chrono-replay
python -m unittest tests.test_ir_chrono
```
