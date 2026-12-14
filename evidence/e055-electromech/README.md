# E055 — sourced DC gearmotor screening of the E028 stage demand, 2026-12-13

E023's missing item was one coupled electromechanical system with sourced motor data. This
experiment screens the verified E028 stage demand against a real, cited brushed-DC gearmotor
instead of the illustrative motor records used so far (E012, E038, E044).

## Source

- Product: Pololu Corporation, item #4742, "30:1 Metal Gearmotor 37Dx52L mm 12V (Helical
  Pinion)", <https://www.pololu.com/product/4742>, retrieved 2026-12-13. Full characterisation
  datasheet: <https://www.pololu.com/file/0J1736/pololu-37d-metal-gearmotors-rev-1-2.pdf>.
- Licence: the page and datasheet are Pololu's copyrighted product documentation. Only the
  nameplate figures are stored here, as a summary with the link, not a copy of the text or
  graphs.
- Nameplate figures as published: 12 V; no-load 330 RPM at 0.2 A; extrapolated stall 14 kg·cm
  (1.372931 N·m) at 5.5 A; gear ratio 30:1; recommended upper limit for continuously applied
  loads 10 kg·cm (0.980665 N·m); recommended instantaneous limit 25 kg·cm (2.4516625 N·m);
  general recommendation to stay at 25 % or less of stall current. The page states a maximum
  power of 12 W for this ratio (the gearbox-load footnote applies to the 70:1 and higher
  ratios only).
- The source itself warns that the stall torque and current are extrapolations, not
  sustainable operating points. That warning is carried into the report limitations.

## Declared before the run

Model: permanent-magnet DC line anchored on the nameplate points - winding resistance V/I_stall,
output torque proportional to current above the (constant) no-load draw, so the torque-speed
line passes through both published points. Supply voltage scales stall current as V/R and
no-load speed linearly with V. Gates, fixed before running: the demand point must lie inside
the envelope at the required speed, the current must stay at or below 25 % of stall current,
and a continuous-duty load must stay under the published 10 kg·cm limit.

Demand, from the verified E043/E028 load case: the driver shaft carries the driven peak torque
0.31668063134615104 N·m referred through the -2 ratio, i.e. 0.15834031567307552 N·m at 90 rpm.
Two declared cases: that demand, and the doubled load.

## Results

- Identity check on the source's own numbers: the line maximum T·ω/4 is 11.861 W against the
  stated 12 W, a 1.16 % difference, inside the declared 5 % tolerance. The rated-voltage
  envelope reproduces the nameplate exactly, and R = 12/5.5 = 2.1818 Ω.
- The E028 stage demand passes: 0.15834 N·m against 0.998495 N·m available at 90 rpm (margin
  0.840 N·m), 0.811 A = 14.75 % of stall current, steady 291.94 rpm at that load, 49.7 %
  electrical-to-mechanical efficiency at the operating point.
- The doubled load is rejected and kept: 1.422 A = 25.86 % of stall current, above the
  manufacturer's 25 % guideline, with the same envelope margin still positive - the gate that
  binds is the thermal recommendation, not the torque line.
- Implied drivetrain efficiency from the motor-shaft electrical constants referred through the
  30:1 ratio: 77.4 %, diagnostic only (assumes SI torque and back-emf constants are equal and
  constant friction).

## Limitations

- Constant friction torque and a linear torque-speed line; no winding inductance, brush drop,
  temperature rise, duty-cycle thermal model or controller dynamics.
- Stall torque and current are the source extrapolations; the manufacturer warns they are not
  sustainable operating points.
- The current guideline is the manufacturer's recommendation, not a measured thermal limit.
- The demand is the peak of a sampled ideal-ratio run; no gearbox efficiency or losses are
  applied between motor and stage.
