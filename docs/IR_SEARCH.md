# IR synthesis and rod refinement

The outer [run envelope](AGENT_INTERFACE.md) remains version 1. Use a fresh
output path for each command. Python 3.13.14 with NumPy 2.3.5 and SciPy 1.17.0
ran these deterministic development cases on Windows 11, Ryzen 9 8940HX.
All example inputs are assumptions. None is a reserved benchmark.

## Contracts

For `ir_search`, spec v1 retains the E045 grid. In v2, use
[ir-pin.json](../examples/ir-pin.json). Supply each slider's pin diameter in
metres and nominal rod-eye pressure limit in Pa, plus force tolerance in N.
The key sets are closed. An unsupported constraint is an input error.
The optional boolean `prefilter_stroke` on either version compiles each choice,
records exact stroke failures and skips dynamics only for those failures.
Other violations on skipped designs are unknown. Leave it off to retain
load histories at the level of the original grid summaries.

Each guide passes through the crank pivot. With rod length L greater than
crank radius r, the positive closure has stroke 2r. V2 keeps both exact and
sampled travel. The load is a constant signed force along the guide. Gravity
is 9.81 m/s² along negative world Y. A revolute residual is slider position
minus rod endpoint, so its two unscaled multipliers are the Cartesian force
F on the slider in N. Nominal projected pressure is |F|/(diameter × link
thickness). The hole removes no mass in this proxy. Diameter must be smaller
than link width. No edge distance, local contact stress, fatigue or wear gate.

For every sampled survivor, solve the slider force independently of constraint
multipliers in a guide-aligned frame. The crank pin is (s,h), the rod vector
is d=(b,−h) where b²=L²−h². At constant crank speed ω, squared rod speed is
ω²s²/b² and rod angular acceleration is h(ω²−ω²s²/b²)/b. Differentiate
the closure to obtain slider and rod COM accelerations. The slider's axial
balance gives Fx. With R equal to rod mass times its COM acceleration less
gravity acceleration, the end forces on the rod are R+F and −F. Solve
−d × (F+R/2) = Iα for Fy. Compare world vectors at each phase. Pose and
energy torque checks use the E045 reference. The methods share geometry,
loads and mass proxies. This is an internal numerical comparison.

For `ir_refine`, spec v1 wraps an IR v2 `grid` and `max_evaluations` (3–100).
Only one output is supported. The baseline must produce a verified winner.
Retain its stage, radius and guide orientation, vary only rod length within
the grid extremes. The entire interval must exceed crank radius. A reversing
1:1 winner cannot yet be isolated from direct drive. Reserve at most 180
samples per output cycle to allow doubling. COBYLA works in normalized
length and mass with pressure and torque inequalities. Its function call
budget excludes the baseline and final check. Identical trial lengths reuse
the cached result. Check optimizer termination independently of design status.
The lowest-mass passing trial must improve on the baseline and pass at twice
the resolution. From E048, each trial also checks local pressure maxima
around sampled peaks. Final pressure uses 3840 points and local refinement.
Neither torque nor pressure has a certified continuous upper bound.

## Reproduction

Spec v3 of `ir_search` requires a `kind` on every output. Choose `slider`
or `yoke`. The latter adds `slot_length_m`, uses the slider box dimensions
and removes a centered rectangular through slot whose width equals pin
diameter. Its length must accommodate 2r plus the diameter with positive
outer ligaments. The rod grid applies only to sliders. A yoke-only request
can omit it. The pin-on-line constraint is frictionless. Pressure uses
slider thickness. Check both dead centres analytically under the constant
load and constant speed assumptions. See [mixed request](../examples/ir-mixed.json).
V3 fixes the topology per output. The continuous refiner supports v2 only.

Use `python -m mechforge.ir_chrono SOURCE REQUEST.json` to recompile a verified
winner into an E017 request. It requires intact unsigned artifacts and matching
output metadata. Replay with the same compiler revision because a later mass
model could differ. See [E051](../evidence/e051-ir-chrono/) and
[E052](../evidence/e052-mixed/). The additional `compare_pin_forces` check
requires the archived Chrono input to match the recompiled graph and tolerances.

```sh
python -m mechforge.run execute examples/ir-pin.json --out build/coarse
python -m mechforge.run execute evidence/e046-pin/240/request.json --out build/fine
python -m mechforge.run execute evidence/e048-pressure/redesign/request.json --out build/refined
python -m mechforge.run execute evidence/e047-refine/infeasible/request.json --out build/stop
python -m evidence.e048-pressure.challenge
python -m evidence.e049-corners.run build/corners
python -m mechforge.run execute evidence/e050-prefilter/run/request.json --out build/filtered
python -m mechforge.run verify build/refined
python -m unittest tests.test_ir tests.test_ir_refine
```

## Evidence ledger, 2026-12-13

| Experiment and solver revision | Measured outcome | Decision |
|---|---|---|
| [E046](../evidence/e046-pin/) dc3cc58 | 8/8 solved at each resolution. Two stroke-only, one pressure-only, two torque-only and two joint pressure/torque rejections. The 15 mm crank and 80 mm rod passed both. Worst force difference 6.06e−12 N or less. Search plus verification took 2.69 and 3.99 s. | All three gates change the feasible set. |
| [E047](../evidence/e047-refine/) 2ffbe46 | 17 COBYLA calls, 16 unique trials in 14.12 s. Moving mass dropped from 48.8006 g to 38.7648 g. The 0.01 N m case stopped before optimization in 1.58 s. | **Reject the nominal proposal** under E048. Its original 240-point result is preserved. |
| [E048](../evidence/e048-pressure/) 1c62fe6 | At 3840 angles E047 reached 900002.357 Pa. Repeating the search with peak refinement took 14.41 s. The 40.049091 mm rod reached 899999.951 Pa on the dense grid and 899999.999927 Pa after polishing. | Passes this numerical check with effectively zero margin. |
| [E049](../evidence/e049-corners/) 9313165 | 24.08 s for 24 runs. The 40.049091, 45 and 80 mm rods passed 4, 6 and 8 corners. Worst pressures were 918543, 903301 and 867046 Pa respectively. | Only 80 mm passed all tested perturbations. Interior values remain unverified. |
| [E050](../evidence/e050-prefilter/) c8f9995 | Same 54 choices and rejection lists as E045, 52 early exits and two verified survivors. Zero measured mass or torque difference on survivors. Search 6.72 s and verification 7.25 s versus 119.85 and 5.44 s locally without filtering. | Opt in when rejected-design loads are unnecessary. Machine load differed. |

Use the listed historical revision to recreate superseded behavior. The current
refinement task intentionally rejects the E047 between-sample violation.
All experiments retain raw candidate outcomes in run folders. No stochastic seeds,
material certification, physical testing or global optimality claim.
