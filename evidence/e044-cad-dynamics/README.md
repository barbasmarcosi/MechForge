# E044: Chrono dynamics of the CAD-derived assembly, and a rejected tooth clearance case (E019)

Status: EXECUTED. Criteria committed before the run (9a8894e, forward step fixed in 8d8802a before any
run). Chrono matches the native solver on the CAD-derived assembly in all three cases. The tooth
clearance step failed on the first run because of a check that gated FCL continuous collision while it
was off; with that check fixed, the rerun passes, and the 80 µm short centre distance is rejected for
tooth interference by both OpenCASCADE and the certified sweep.

## What runs

The assembly graph is the 5 mm bore stage from E036 (`evidence/e036-cad-mass-feedback/cad`): CQ Gears
CAD masses and inertias, CAD centre distance and pivot anchors, plus the compiled crank, rod and
slider (those three carry only the compiler's CAD mass proxies, with no axial placement). E043 regenerated the same CAD gears and got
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
slider have no axial placement. Exit criteria of E019 not covered here: continuous collision with FCL stays
rejected (E031), and no collision check of the linkage.

## First run (`run/`, `run/summary-first.json`)

- Chrono: all three cases pass the E017 rule (details below).
- `gear_cad_delta80um`: checks pass; OpenCASCADE finds common volume at every reduced-centre pose.
- `clearance_delta80um`: **checks_failed**. All method checks pass, and the sweep reports contact for
  the reduced centre distance. The one failed check is `fcl_ccd_agrees_contact`: FCL continuous
  collision was off (`ccd_steps` 0, as in E028, since E031 rejected it), so it had no answer, and the
  check counted "no hits" as a failure. The same logic counted "no hits" as agreement on clear pairs,
  so in E028 `fcl_ccd_agrees_clear` passed without CCD having run. Neither result says anything about
  FCL CCD.

Fix after this run (`mechforge/collision.py`): with `ccd_steps` 0 the CCD gates are not evaluated and
each gear pair is marked `fcl_ccd_status: not_run`. This run stays recorded as failed; the clearance
step is rerun once with the fixed code into `run/clearance_delta80um_run2`. No other check changed.

## Chrono results (first run, unchanged)

| case | worst error vs tolerance | status |
|---|---|---|
| prescribed nominal 60 rpm | driver torque 1.6e-9 N·m (tol 1e-5); reactions 4.0e-8 N (tol 1e-3); angle 7.4e-9 rad | pass |
| prescribed loaded 90 rpm | driver torque 1.1e-8 N·m; reactions 9.8e-8 N; angle 1.4e-8 rad | pass |
| forward loaded, motor 1.0 N·m | angle 1.2e-7 rad; work 1.5e-8 J; energy 6.8e-8 J; 200 substeps chosen by the E030 policy | pass |

The compared reactions include both gear pivots and the crank pin (peak 15.9 N in the loaded case),
which are the inputs E043 uses for the shaft loads. The driver torque reverses sign twice per
revolution (−0.63 to +0.63 N·m in the loaded case), so both engines cover the load reversal.

## Clearance rerun (`run/clearance_delta80um_run2`, `run/summary-clearance-run2.json`)

All checks pass. FCL CCD is reported `not_run` for each gear pair.

| centre distance | flank-gap formula | sweep | certified lower bound |
|---|---|---|---|
| nominal 13.50 mm | 17.4 µm | clear, min 17.0 µm | 9.1 µm |
| +80 µm | 44.8 µm | clear, min 45.0 µm | 24.5 µm |
| −80 µm | −10.0 µm | contact | none: rejected |

All six run folders verify valid.

## What E019 still lacks

The crank, rod and slider only have the compiler's CAD mass proxies (link plates, slider box), with no
axial placement relative to the gears, so nothing checks clearance between linkage parts or between
the linkage and the gears. FCL continuous collision stays rejected (E031); the certified
sweep is the clearance method.
