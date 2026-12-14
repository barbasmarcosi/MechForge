# E059 — controller variants on the coupled drive, 2026-12-13

E057 left two declared gaps: more settled revolutions, and what a controller could do about
the failures. This experiment runs three declared controller variants on the same sourced
motor and mechanism, with a 2.4 s duration (dt 2.4 ms coarse, 1.2 ms refined - inside the
solver's step budget), so up to three complete revolutions after settling feed the statistics.

## Declared variants

- `soft_proportional`: gain 0.1 N·m·s/rad, the E056/E057 controller, now over a longer run.
- `stiff_proportional`: gain 1.0, no current limit.
- `current_limited`: gain 1.0 with the manufacturer's 25 % stall-current guideline enforced as
  a drive cap, implemented without touching the solver: the record's stall torque is capped at
  the guideline-equivalent torque, and the solver's envelope then keeps armature current at or
  below the fraction at every speed. Under that cap the effective continuous capability is
  min(0.981, 0.304) = 0.304 N·m - the published 10 kg·cm continuous limit is a gearbox load
  limit that draws about 72 % of stall current, while the 25 % guideline is thermal; the
  smaller of the two is derived here, not invented.

Gates unchanged: 5 % speed band, 25 % stall-current guideline on the whole-revolution steady
accounting, published instantaneous torque limit, 1e-3 J energy residual, 10 % quasi-static
agreement. Rotor inertia (1e-3 kg·m²) and gains remain declared assumptions.

## Results

- `soft_proportional`: 2 settled revolutions, quasi-static agreement 0.19 %, steady current
  25.8 % - the same two failures as E057, now over more revolutions. Robust, not a fluke of
  the window.
- `stiff_proportional`: the speed band **passes** (final 90.99 rpm against a 90 rpm target, 3
  settled revolutions, quasi-static agreement 0.07 %) - but it draws the full stall current at
  every torque reversal (peak fraction 1.0) and fails the declared energy-residual gate at
  this step size. A stiffer controller trades the speed-band failure for a thermal and a
  numerical one.
- `current_limited`: the guideline holds by construction (peak fraction exactly 0.25), and the
  mechanism **cannot reach the target**: it settles at 38.0 rpm against 90 requested. The
  current-guideline failure is structural, not a tuning artefact - the load demands more
  current than the manufacturer's thermal recommendation allows at this speed.

## Conclusion for E023

The sourced motor cannot drive this mechanism at 90 rpm inside its own continuous-duty current
recommendation, under any of the three controllers. The ways out are all design decisions with
sourced inputs: a bigger motor, a lighter mechanism, or a declared higher current fraction -
and that last one needs the thermal data the source does not publish. What remains for the
exit: sourced rotor inertia, a thermal model, and that owner decision.

## Limitations

- Rotor inertia and the two gains are declared assumptions; no current-limited controller
  hardware is modelled beyond the torque cap.
- Constant friction torque, linear torque-speed line, no winding inductance or brush drop.
- The stiff variant's energy-residual failure is reported at the declared gate; a finer step
  could change it and was not tuned to make it pass.
