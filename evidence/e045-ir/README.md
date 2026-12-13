# E045: typed-port IR with branching, and a search on an unseen requirement (E021)

Status: EXECUTED, checks pass. The unseen requirement was committed (eb5318f) before it was run. All
54 candidates were evaluated; 2 are feasible and both pass the independent check.

## What was built (`mechforge/ir.py`, task `ir_search`)

- **IR:** components with typed ports (`rotary`, `pin`, `linear`): motor, gear stage, crank, rod,
  slider. A rotary output may feed several inputs (branching); a pin has exactly one consumer; linear
  ports are named functional outputs. The checker rejects type mismatches, inputs with two sources or
  none, unused pins and rotary outputs, cycles, and components the motor does not drive. A design is
  compiled to the existing planar graph and solved by `planar.Mechanism`.
- **Search:** for a requirement with one to three outputs (strokes per minute, stroke range, load),
  the finite option grid (stage ratios, crank radii, rod lengths, slider axis directions) is
  enumerated exhaustively. Each output takes the direct shaft or a gear stage whose ratio gives its
  frequency; outputs on the same ratio share one stage. Gates: frequency, stroke range, peak motor
  torque. Order: moving mass, then peak torque.
- **Independent check of every feasible candidate:** closed-form slider-crank geometry for every body
  pose, and the driver torque from an energy balance (kinetic and potential energy differentiated
  along the motion, minus the power of the slider loads). It does not use the constraint Jacobian or
  the multipliers. Tolerances: pose 1e-9, torque 1e-8 N·m. Closed-form stroke and frequency must also
  meet the requirement.

Development (seen while writing the code): `ir_examples.development()` (60 rpm, two outputs at 60 and
120 strokes/min), plus hand-built designs with a −3 stage and a 90° branch. On `development()`: 32
candidates, 8 feasible, all 8 verified (torque error ≤ 4.7e-11 N·m).

## Unseen requirement (`ir_examples.unseen()`), declared before any run

Motor 50 rpm. Three outputs from one motor, peak motor torque ≤ 1.5 N·m:

| output | strokes/min | stroke | load along the axis | axis options |
|---|---|---|---|---|
| press | 150 | 24 to 26 mm | 12 N | 0, 180° |
| feeder | 50 | 38 to 42 mm | 6 N | 0 |
| ejector | 100 | 18 to 22 mm | 4 N | 0 |

Options: stage ratios −2, −3; crank radii 10, 12.5, 20 mm; rod 60 mm; 120 samples per output cycle.
This needs three branches from the motor (direct, −2 and −3 stages), which no single-chain grammar
before E045 could express.

## Declared checks

- Every candidate in the 54-point space is evaluated; nothing is pruned before the gates.
- Every feasible candidate passes the independent check within the tolerances above; one failure
  makes the run `verification_failed`.
- Report the space size, evaluations, feasible count and wall time. The winner is the best of this
  finite grid, not a global optimum.

## Results (`run_unseen/`, verifies valid)

| quantity | value |
|---|---|
| space / evaluated / solved | 54 / 54 / 54 |
| feasible / verified | 2 / 2 |
| wall time | search 56.2 s, verification 2.9 s |
| worst pose error vs closed form | 6.8e-13 |
| worst torque error vs energy method | 5.1e-11 N·m |

Winner: press on a −3 stage, 12.5 mm crank, axis 180°; feeder on the motor shaft, 20 mm crank;
ejector on a −2 stage, 10 mm crank; all rods 60 mm. Strokes 25.0, 40.0 and 20.0 mm at 150, 50 and 100
strokes/min, peak motor torque 0.597 N·m, moving mass 130.7 g. The other feasible candidate differs only
in the press axis (0°) and needs 0.604 N·m.

Every rejection is a stroke failure: each stroke range admits exactly one of the three radii, so the
grid fixes the radii and the search mostly chooses the press axis. The torque gate (1.5 N·m) never
binds. This shows that the IR expresses and solves a three-branch machine and that every returned
candidate checks out independently; it is not a hard search problem.

## What E021 still lacks

- The IR library has only motor, gear stage, crank, rod and slider: no yoke, four-bar, rocker or
  rotary output yet.
- SciPy constrained continuous search is not evaluated; this search is a finite grid.
- The pymoo seed 14 failure from E039 stays recorded.
