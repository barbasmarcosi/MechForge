# E057 — whole-revolution steady accounting of the coupled startup, 2026-12-13

Methodological revision of [E056](../e056-electrodrive/README.md), same source, same motor,
same mechanism, same declared gates. E056 measured the steady state over the last 20 % of the
run, a window that is not a whole number of revolutions; it under-reported the steady current
(23.70 % against a full-cycle quasi-static prediction of 25.84 %) and overstated the
quasi-static disagreement (9.64 %). Per the revision policy, the method change is declared
here before the corrected evidence: steady state is measured over every complete revolution
after the speed first reaches the target, and the quasi-static comparison uses the same
complete revolutions. Nothing about the gates changed: 5 % speed band, 25 % of stall current,
published 10 kg·cm continuous limit, 10 % quasi-static agreement, declared rotor inertia and
controller gain.

## Results, run of 2026-12-13

- The independent quasi-static prediction and the forward transient now agree to **0.19 %**
  (0.31640 N·m predicted against 0.31579 N·m measured over the complete revolution). The
  forward solver and the static model describe the same load.
- The whole-revolution steady current is **25.80 % of stall current, above the manufacturer's
  25 % guideline**: kept as `steady_current_above_guideline`. Combined with E055's static
  prediction (25.84 % for the doubled load, this experiment's quasi-static 25.84 %), the
  answer is consistent across all three paths: this motor cannot hold this mechanism at
  90 rpm inside its own continuous-duty current recommendation. A bigger motor, a lower load
  or a shorter duty would be required.
- The declared 5 % speed band still fails at 9.6 % ripple (`startup_speed`), also kept: the
  P-controlled load reverses every revolution and the speed swings with it.
- The spin-up peak (69.8 % of stall, 0.9425 N·m) stays reported, not gated.
- One complete revolution after settling was available inside the declared 1.2 s duration and
  the solver's step budget; a longer duration needs a lower step count per second and is
  recorded as the way to add revolutions, not a change of gates.

## Limitations

- One complete settled revolution; more revolutions would strengthen the peak statistics.
- Rotor inertia and controller gain remain declared assumptions; the source publishes neither.
- No current-limited controller: the proportional drive saturates at the envelope during
  spin-up.
- Constant friction torque, linear torque-speed line, no winding inductance or thermal rise.
