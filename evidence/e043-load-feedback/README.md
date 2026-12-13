# E043: load feedback from the CAD assembly into the shaft screen (E018)

Status: CRITERIA DECLARED, NOT YET RUN. This file was committed before the run.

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
