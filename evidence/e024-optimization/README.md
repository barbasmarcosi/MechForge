# E024 — Optimization profile: pymoo, SALib, OpenMDAO, NetworkX, python-control

Task `complementary_checks` (mechforge/complementary.py, worker mechforge/workers/opt_tools.py).
Every tool is scored against a reference that does not come from the tool itself. Native MechForge
evaluations stay in the core; the worker only sees tables, samples and numbers.

Run: `run/` (request, result, manifest; `python -m mechforge.run verify evidence/e024-optimization/run` is valid).
Command:

    MECHFORGE_PYTHON_OPTIMIZATION=<optimization venv>/bin/python python -m mechforge.complementary_examples OUT

Environment: Python 3.13 venv, `requirements-optimization.txt` (pymoo 0.6.2, SALib 1.6.0,
OpenMDAO 3.45.2, NetworkX 3.7, control 0.10.2, numpy 2.3.5, scipy 1.17.0). Licenses read from the
installed metadata: Apache-2.0 (pymoo, OpenMDAO), MIT (SALib), BSD-3-Clause (NetworkX, control).
One transitive dependency is LGPL-2.1-or-later (moocore, pulled by pymoo). The venv is 521 MB,
mostly matplotlib and pandas pulled as dependencies.

Result: 31 of 31 checks pass. Worker wall time 3.2 s; the whole run took under 20 s on this machine.

## pymoo (NSGA-II) on the E014 stage design space

- Space: 8 modules × 52 driven tooth counts (9–60) × 10 bores (3–12 mm) = 4160 designs, evaluated
  exhaustively with the native `stage.search` (gear screen plus both shaft screens), max centre
  distance raised from 50 to 60 mm so the space has a real trade-off. 1688 designs are feasible.
- Objectives: centre distance and the larger shaft von Mises stress, both minimised. True Pareto
  front from the enumeration: 150 designs.
- NSGA-II, population 40, 40 generations, integer variables, 5 seeds. Each run looked at about
  1000 distinct designs (24 % of the space).
- Pre-registered gate: every returned design feasible and normalised hypervolume ratio ≥ 0.99.

| seed | hypervolume ratio | true-front designs found (of 150) | distinct designs evaluated |
|---|---|---|---|
| 1 | 0.99748 | 31 | 1003 |
| 2 | 0.99942 | 26 | 991 |
| 3 | 0.99615 | 28 | 1018 |
| 4 | 0.99820 | 34 | 1023 |
| 5 | 0.99197 | 33 | 1048 |

The population of 40 can hold at most 40 front points, so it never returns the whole front of 150;
the hypervolume shows the front it returns is close to the true one. In this space exhaustive
enumeration is cheap, so pymoo is not needed here; the run shows the adapter and its scoring.

## SALib (Sobol indices)

- Ishigami function (a = 7, b = 0.1), 81 920 Saltelli samples: worst index error 0.00041 (S1 of x3) against the
  exact indices (limit 0.02). The worker's own Ishigami formula matches SALib's to 0.0.
- Native driven shaft of the E014 winner (bore 5 mm, centred mesh load), 24 576 samples,
  inputs uniform: tangential force ±10 %, span ±5 %, diameter ±0.5 %, Young's modulus ±5 %
  (illustrative ranges, not measured tolerances). The native peak deflection equals
  64·F·L³/(48·E·π·d⁴) to 8.7e-16 relative on every sample, so its exact Sobol indices follow from the
  product of independent power laws. Worst SALib error against them: 0.00018 (limit 0.03).
  Span dominates deflection (S1 0.633), then force (0.282), Young's modulus (0.071), diameter (0.011).
- Von Mises stress indices are reported (force 0.84, span 0.14, diameter 0.019, Young's modulus 0)
  with their bootstrap intervals, but no exact reference was built for them, so they are not gated.

## OpenMDAO (minimum shaft diameter)

- Same driven shaft; minimise d subject to von Mises ≤ 100 MPa and deflection ≤ 20 µm. Explicit
  component with hand-written partials, SLSQP.
- Result 4.570913741 mm, stress-limited, against the closed form 4.570913741 mm (relative 3.8e-16).
- `check_partials` against complex step: 0.0 relative error. Fault injection: changing the stress
  partial from −3 to −2 gives 0.333, so the check catches a wrong derivative (run by hand, not kept
  as a test because the worker is a standalone file).
- The native shaft screen evaluated at 1 − 1e-5 and 1 + 1e-5 times the optimum fails
  (100.003 MPa) and passes (99.997 MPa) respectively.

## NetworkX (joint graph topology)

Five planar examples (four-bar, loaded four-bar, slider-crank, Scotch yoke, geared yoke): graph
connected, every body reachable from ground, Gruebler count 1 in every case, equal to the mobility from
the rank of the native constraint Jacobian at the initial pose (smallest kept singular value 0.618 or
more, no near-zero ones). The geared yoke has 2 independent loops. This checks topology only; the
rank is checked at one pose.

## python-control (PI speed loop)

Plant 1/(J s + b) with J = 2e-5 kg·m², b = 1e-4 N·m·s, PI kp = 2e-3 N·m·s, ki = 5e-2 N·m
(illustrative values, no motor data). Closed-loop poles −68.51 and −36.49 rad/s match the roots of
J s² + (b + kp) s + ki exactly; the step response matches the analytic partial-fraction response to
2.2e-15; DC gain 1; phase margin 79.1°. No motor model, current loop, saturation or delay.

## Not claimed

No design here is validated for manufacture. The stage and shaft models are the E013/E014
screens with their stated limitations (nominal static stress, no fatigue, no stress concentration).
