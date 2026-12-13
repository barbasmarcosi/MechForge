# E044: Chrono dynamics of the CAD-derived assembly, and a rejected tooth clearance case (E019)

Status: CRITERIA DECLARED, NOT YET RUN. This file was committed before the run.

## What runs

The assembly graph is the 5 mm bore stage from E036 (`evidence/e036-cad-mass-feedback/cad`): CQ Gears
CAD masses and inertias, CAD centre distance and pivot anchors, plus the compiled crank, rod and
slider (those three are planar bodies with no CAD solid). E043 regenerated the same CAD gears and got
the same masses.

1. Chrono `prescribed_speed`, both E015 load cases: `nominal` (60 rpm, 10 N on the slider) and
   `loaded` (90 rpm, 15 N), 360 samples. Compared with the native inverse dynamics: poses, velocities,
   accelerations, driver torque and every revolute reaction, including the two gear pivots that E043
   uses for the shaft loads.
2. Chrono `forward` with the E030 substep policy: `loaded` case, motor rotor inertia added to the driver
   body as `actuation.startup` does, constant 1.0 N·m motor torque, 0.005 N·m·s damping, 2 rad/s
   initial speed, 100 steps of 0.5 ms. Compared with the native RK4 refined 10×.
   Declared first as 200 steps of 1 ms (9a8894e). Building that request stopped on input validation
   before any run: the native reference rejects an angular step above 0.2 rad, and with the rotor
   inertia the driver passes that speed. The step and count were changed before anything ran; no
   result existed to look at.
3. Tooth clearance with a case that must be rejected: CQ Gears for the same pair with
   `center_delta_m` = 80 µm, then the FCL certified sweep. The flank-gap formula from E028 (17.4 µm at
   nominal, minus 80 µm × sin 20°) predicts about −10 µm for the reduced centre distance, beyond the
   5 µm geometry tolerance: interference.

## Declared checks

- Chrono: the E017 tolerance rule, unchanged (positions 1e-6 m, angles 1e-5 rad, velocities 1e-4 m/s,
  angular velocities 1e-3 rad/s, accelerations 0.2 % of the native peak, driver torque 1e-5 N·m,
  revolute reactions 1e-3 N, work and energy 1e-6 J, constraint violation 1e-9). Any failed metric is
  reported as a failure; no rerun with other settings counts as a pass for this run.
- Clearance: the existing `gear_cad` and `collision_sweep` checks, unchanged. Expected: nominal and
  increased centre distance clear with a positive certified lower bound; reduced centre distance
  detected as interference by OpenCASCADE (common volume) and by the sweep (contact). That reduced
  case is the rejected assembly: a centre distance 80 µm short makes the teeth collide.

## Shared assumptions and known differences

Both engines model the stage as an ideal ratio (Chrono: shafts plus an ideal gear), so neither has a
mesh force or tooth contact; E043 rebuilds it outside. No friction, backlash in the dynamics, joint
clearance or compliance. The collision check covers the gear teeth only, because the crank, rod and
slider have no CAD solids. Exit criteria of E019 not covered here: continuous collision with FCL stays
rejected (E031), and no collision check of the linkage.
