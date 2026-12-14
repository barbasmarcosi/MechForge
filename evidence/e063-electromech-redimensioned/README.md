# E063 — re-dimensioned maxon drive after the gearhead-limit audit, 2026-12-14

The gearhead-limit audit added to `electromech.reflect` rejected E062's combination
fail-closed: the DCX 22 L 18 V winding no-loads at 11700 rpm while the sourced GPX 22 UP
111:1 input limit is 10000 rpm, and the reflected instantaneous torque (38.56 N·m) exceeded
the gearhead's 5.3 N·m intermittent limit - the previous transient had applied 9.5 N·m to the
crank with no gate noticing. Both facts are recorded in evidence/e062-electromech-maxon.

## The re-dimensioned drive, all sourced

- Motor: maxon DCX 22 L, 9 V, precious metal brushes, ball bearings
  (https://www.maxongroup.com/maxon/view/product/motor/dcmotor/DCX/DCX22/DCX22L01EBKL524):
  no-load 5870 rpm at 34 mA; nominal torque 21.4 mNm at 1.5 A; stall 0.191 N·m at 13.1 A;
  R 0.687 Ω; torque constant 14.6 mNm/A; rotor inertia 9.82 g·cm²; thermal 13.6 + 4.57 K/W,
  winding time constant 23.4 s; max winding +100 °C; max motor speed 7160 rpm.
- Gearhead: maxon GPX 22 UP, 3-stage, 62:1
  (https://www.maxongroup.com/maxon/view/product/gear/planetary/GPX/GPX22/GPX22-3-Stufig-UP/GPX22UPKLSL62D0CPLW):
  max continuous torque 4.3 N·m, max continuous power 20 W, max continuous input speed
  10000 rpm. The 3-stage UP efficiency figure (90 %) is sourced from the same version's 111:1
  page. Input-speed check at no load: 5870 <= 10000 ✓; at the 90 rpm operating point the motor
  turns 5580 rpm ✓; motor max speed 7160 rpm ✓.

## Declared gates

Unchanged from E055-E062, now including the gearhead mechanical limits as gates: reflected
torque limits capped at min(motor reflected, gearhead), transmitted power against the
gearhead's continuous/intermittent power, input speed at the operating point, steady winding
temperature on the whole-revolution current, adiabatic transient winding temperature from the
sourced capacitance, and the energy gate applied to the delivered (refined) trajectory.

## Results

- Static screen: the E043 crank demand (0.3164 N·m at 90 rpm) passes - 0.4219 A, winding
  27.2 °C against the sourced +100 °C limit. Twice the demand fails on the envelope and is
  kept: the gearhead-capped margin is real, unlike the fictional 38 N·m the previous model
  credited.
- Coupled transient: the recorded failures are `startup_speed` and `time_refinement` - with
  the gearhead-capped torque the proportional controller at gain 1.0 leaves speed ripple above
  the declared 5 % band, and the coarse/refined convergence delta exceeds its gate. Both stay
  in the record for the next controller iteration; the speed itself converges to 93.02 rpm
  with quasi-static agreement 0.08 %, steady current fraction 3.2 %, adiabatic transient
  winding 25.02 °C.
- `gear_limits_binding` in the report shows exactly which limits the gearhead imposes on the
  reflected drive: the stall and instantaneous torque caps.

## Status

The substituted drive meets the static functional requirement inside every sourced limit; the
transient controller tuning is open work, recorded with its failures. No physical measurements.
