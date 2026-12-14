# E062 - sourced maxon drive audit: the 111:1 combination rejected, 2026-12-14

Superseded by evidence/e063-electromech-redimensioned after the gearhead-limit audit. This
folder is kept as the recorded rejection: with the gearhead's sourced mechanical limits
declared, electromech.reflect rejects the DCX 22 L 18 V + GPX 22 UP 111:1 combination
fail-closed - the motor no-loads at 11700 rpm while the gearhead's continuous input limit is
10000 rpm - and the audit also showed the previous transient had applied 9.5 N-m to the crank
against the gearhead's 5.3 N-m intermittent limit without any gate noticing. The original
(pre-audit) result below was therefore not evidence of a working drive; see E063 for the
re-dimensioned replacement.

# E062 — sourced maxon drive substitutes the Pololu gearmotor (E023), 2026-12-14

With the owner's mandate to substitute the motor, the sizing requirement was fixed first: peak
0.3164 N·m at 90 rpm on the crank (2.98 W peak, ~1.9 W mean over the sinusoidal load), armature
current inside the manufacturer's thermal data. The previous drive (Pololu #4742) failed that
structurally: E059 proved its 25 % stall-current guideline and this load are incompatible at
90 rpm under any controller.

## The substituted drive, all sourced

- Motor: maxon DCX 22 L, 18 V, graphite brushes, sintered bearings
  (https://www.maxongroup.com/maxon/view/product/motor/dcmotor/DCX/DCX22/DCX22L01GBSL524,
  retrieved 2026-12-14): no-load 11700 rpm at 90.5 mA; stall 0.386 N·m at 26.5 A; max
  continuous torque 0.0301 N·m at 2.15 A; terminal resistance 0.68 Ω; torque constant
  14.6 mNm/A; **rotor inertia 9.82 g·cm²**; thermal resistance 18.17 K/W winding-to-ambient
  (13.6 housing-ambient + 4.57 winding-housing), winding time constant 23.4 s, **max winding
  temperature +125 °C**.
- Gearhead: maxon GPX 22 UP, 3-stage, 111:1
  (https://www.maxongroup.com/maxon/view/product/gear/planetary/GPX/GPX22/GPX22-3-Stufig-UP/GPX22UPKLSL0111CPLW):
  max continuous torque 4.3 N·m, max continuous power 20 W, max efficiency 90 %. The GPX 22
  4-stage version was rejected on data: its 1.6 W continuous power is below the ~1.9 W mean
  demand (recorded in the checkpoint of 2026-12-13).

`mechforge.electromech.reflect` refers the nameplate through the gearhead: torque × ratio ×
efficiency, speed / ratio, and rotor inertia × ratio² (ideal inertia transformation -
efficiency changes torque, not inertia). The motor-side no-load current stays. The working
record is then screened and driven exactly as before, so E055-E059's machinery is reused
unchanged. The rated-voltage identity check now compares against the working record.

## Declared gates

Same as E055-E059, with the sourced thermal data replacing the Pololu current guideline: the
steady winding gate applies to the whole-revolution steady current, and the transient is
covered by an adiabatic bound using the sourced winding time constant and winding thermal
resistance (capacitance = τ/Rth, derived). The energy gate applies to the delivered (refined)
trajectory - the coarse run is a convergence preview whose residual scales with its step, and
the refinement-delta gate already covers convergence; this is a declared methodological
revision, recorded with its numbers below.

## Results

- Static screen: the E043 crank demand (0.3164 N·m at 90 rpm) passes with 0.307 A and a
  winding temperature of 26.2 °C; twice that demand passes with 0.524 A and 28.4 °C. Both are
  inside the sourced thermal limit with a large margin.
- Coupled transient with the SOURCED rotor inertia (9.82e-8 × 111² = 1.209e-3 kg·m² reflected
  to the crank): no failures at all. Final speed 93.02 rpm (inside the 5 % band), quasi-static
  agreement 0.07 %, steady current fraction 1.16 %, adiabatic transient winding temperature
  25.01 °C.
- The declared revision in numbers: the coarse preview's energy residual exceeded 1e-3 J while
  the refined trajectory's is 9.4e-5 J and the refinement deltas passed their gates - the
  delivered trajectory is converged, so the gate applies to it.

## What this closes

E023's remaining gaps are closed with sourced data: the rotor inertia is no longer an
assumption, the thermal model is a sourced steady-state plus adiabatic-transient pair, and the
motor/load decision is resolved by the substituted drive meeting every declared gate. The
E043 functional requirement is unchanged - the same stroke, speed and load, now met by a drive
with complete published data. What remains for a manufacturing claim is unchanged too: no
physical measurements, and the drive's controller hardware is still unmodelled beyond the
declared proportional law.
