# E043: load feedback from the CAD assembly into the shaft screen (E018)

Status: EXECUTED, checks pass. The criteria below were committed (0d3ee5a) before the run. With the
real loads, the crank shaft carries 128.6 N factored instead of the 112.3 N mesh-only load the screen
uses (+14.5 %). The 5 mm bore still passes every gate, so the screen's choice stands; 4 mm and 6 mm
are rejected.

## Why

The planar graph models the gear stage as an ideal angular ratio. That joint carries a pure torque, so
the mesh force never appears, and the stage screen sizes each shaft for the factored mesh force alone
(`assembly.py` says so in its limitations). The crank shaft also carries the rod pin reaction, its own
weight and inertia. E043 puts those loads back and re-runs the shaft gate.

## Method (`mechforge/load_feedback.py`, task `load_feedback`)

1. CAD gears (CQ Gears, task `gear_cad`) for bores 4, 5, 5.5 and 6 mm, same spec as
   `evidence/e028-transmission/run2/2_gears` except the bore. A bore whose CAD run does not pass its own
   checks gets no CAD properties and is rejected as `cad_or_geometry`; no annulus fallback.
2. For each bore: attach the CAD masses to the E015 graph (`assembly.attach`), run the unchanged stage
   screen (gear and mesh-only shaft gate) and the unchanged motor steady and startup gates.
3. Rebuild the mesh force from the ratio multiplier at every sample of both steady cases and of the
   refined startup trajectory: tangential |λ|/R_b, separating component tan 20° of that, at the pitch
   point. The startup multipliers are recomputed from J^T λ = M·a − F with the motor rotor inertia on the
   driver body, as `actuation.startup` integrates it.
4. Shaft load = everything acting on the gear body except its ground pivot (mesh force, rod pin
   reaction, gravity, d'Alembert inertia), factored by the same service factor 1.5.

## Declared checks

- Equilibrium: for every sample, each gear body balances with the real mesh force in place of the pure
  ratio torque, relative residual ≤ 1e-9. The rebuilt startup driver multiplier matches the applied
  motor torque within 1e-9 relative. If either fails, the run is reported as failed and no bore decision
  is drawn from it.
- Shaft gate (decision): envelope of the factored peak load magnitude with the factored peak torque,
  load at mid-span, simply supported, against the unchanged limits: von Mises ≤ 100 MPa, deflection
  ≤ 20 µm, deflection refinement ≤ 1e-8 m. The per-sample maximum (each sample's own load and torque)
  is reported but does not decide.
- Gear, motor and startup gates unchanged from E015/E036.
- Decision: the smallest bore that passes every gate. Every other bore is listed with the gate that
  rejected it. If the result differs from the screen's 5 mm, the screen's choice is reported as wrong
  for this load model; nothing is relaxed to keep it.

## Declared assumptions and limits

- The axial layout is not defined (where the gear and crank sit along the shaft, bearing spacing), so
  all in-plane loads are applied together at mid-span of the same 30 mm span as the screen. An
  overhung crank would load the shaft more than this.
- Ideal involute line of action at the pitch point, no friction, tooth compliance or load sharing.
- Nominal static stress only: no fatigue, keys, shoulders or catalog bearing ratings (no sourced data).

## Results (`run/`, `run/summary.json`)

All five run folders verify valid. Every CAD gear run passed its own checks. Equilibrium residual of
the rebuilt loads ≤ 5.0e-16 relative on every bore; startup driver torque matches the applied motor
torque within 4.4e-16 relative.

Factored shaft loads with the 5 mm bore:

| shaft | screen (mesh only) | feedback (all loads) | stress screen → feedback | deflection screen → feedback |
|---|---|---|---|---|
| driver | 112.33 N | 112.32 N | 95.96 → 95.95 MPa | 10.30 → 10.30 µm |
| driven (crank) | 112.33 N | 128.59 N | 76.40 → 85.44 MPa | 10.30 → 11.79 µm |

The driver shaft carries only its gear, so the mesh force is nearly all of it (its own weight takes off
a few hundredths of a newton). The crank shaft adds the rod pin reaction, weight and inertia; the peak
comes from the steady `loaded` case (startup peak 128.17 N). The per-sample maxima equal or stay below
the envelope, as expected.

Decision by bore:

| bore | screen | feedback | rejected by |
|---|---|---|---|
| 4 mm | fail | fail | stress and deflection on both shafts (crank 166.9 MPa, 28.8 µm) |
| 5 mm | pass | pass | winner |
| 5.5 mm | pass | pass | not the smallest |
| 6 mm | fail | (shaft would pass) | gear rim 0.875 mm, below the 1 mm minimum |

The driver shaft at 5 mm is at 96 % of the stress limit with or without feedback; that margin comes
from the mesh force and torque, not from the new loads.

## What this does not close

E018 stays open. The parts are exported separately (E028) but there is no single STEP of the stage with
gears, shafts and bearings at their positions, because the axial layout is not defined. The component
record has no fit assumptions or local ports, and catalog ratings stay withheld (no sourced data).
Results hold only for the mid-span coplanar load assumption above.
