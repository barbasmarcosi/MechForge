# E056 — coupled transient: the sourced gearmotor driving the E043 mechanism, 2026-12-13

Superseded by [E057](../e057-electrodrive-rev/README.md), which corrects the steady-accounting
window and keeps every conclusion of this run as the first attempt. This folder is retained
unedited as the preserved predecessor.

E055 screened the sourced Pololu #4742 statically. This experiment couples it dynamically:
the same cited nameplate drives the compiled E043 mechanism (direct drive, crank 20 mm,
rod 60 mm, slider load 15 N) through the verified startup solver, and the electrical side is
read back out of the transient.

## Declared before the run

Same source and model as E055 (`mechforge/electromech.py`); the braking limit is derived, not
invented: at zero speed a full reverse armature current V/R produces exactly the stall torque.
Rotor inertia 1e-3 kg·m² at the output and controller gain 0.1 N·m·s/rad are declared
assumptions - the source publishes neither - and stay out of the sourced claim. Startup spec:
1.2 s, 1 ms-class step doubled for refinement, target 90 rpm, at least one revolution, speed
band 5 % over the last 20 % of the run, energy residual 1e-3 J, refinement deltas 0.05 rpm and
0.002 revolutions. Coupled gates, fixed before running: steady-tail current fraction at most
25 % of stall (the manufacturer's guideline is a continuous-duty recommendation, so the
spin-up peak is reported and not gated), peak torque under the published 25 kg·cm
instantaneous limit, and agreement of the steady tail peak with an independent quasi-static
prediction - inverse dynamics of the same mechanism at the target speed over 72 samples -
inside 10 %.

## Results

- Preserved failure: `startup_speed`. The P-controlled drive settles with a speed ripple of
  9.6 % around the 90 rpm target in the tail, above the declared 5 % band (final sample
  99.60 rpm). This is a finding about the naive proportional controller on this mechanism -
  the load reverses within each revolution, so the motor alternates motoring and braking -
  not about the motor itself. A speed-band failure stays in the record.
- The steady tail current is 0.2370 of stall, inside the 25 % guideline; the spin-up peak
  reaches 0.6979 of stall (0.9425 N·m, below the 25 kg·cm instantaneous limit). As expected,
  accelerating needs current: the transient exceeds the continuous guideline and the report
  says so instead of gating it.
- The quasi-static prediction of the same load is 0.3164 N·m peak, 0.2584 of stall current;
  the transient tail peak agrees within 9.64 %, inside the declared 10 % tolerance.
- The static cases of E055 reproduce identically in this run.

## Limitations

- The steady-current gate samples only the last 20 % of the run, which is not a whole number
  of revolutions: the quasi-static prediction over the full cycle (25.84 %) exceeds the
  guideline while the windowed tail (23.70 %) does not. Comparing complete revolutions is the
  declared next methodological step.
- Rotor inertia and controller gain are declared assumptions; no current-limited controller:
  the proportional drive saturates at the envelope, so spin-up briefly draws toward stall
  current.
- Constant friction torque, linear torque-speed line, no winding inductance, brush drop or
  thermal rise; the source's stall figures are extrapolations.
- One mechanism, one load case, direct drive; no gearbox losses between motor and crank.
