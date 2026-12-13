# E018 CQ Gears evidence

Backend: cq_gears 0.62 (git meadiode/cq_gears @ e73874cf17a25447a99b1e7c22a4d5af38560e9c, Apache-2.0),
CadQuery 2.8.0, cadquery-ocp 7.9.3.1.1, Python 3.13.18, `cad` profile, run through
`mechforge/workers/cq_gear_pair.py`. Command: `python -m mechforge.gear_examples run OUT`.

Pair: E015 winner geometry, 18/36 teeth, module 0.5 mm, 20 deg, width 4 mm, bore 5 mm, 7850 kg/m^3 (assumed).
Checks are OpenCASCADE measurements of the solids against textbook involute relations (see
`mechforge/gear_cad.py`). Tolerance 5 micrometres, chosen after the first measurement; it is a CAD
modelling tolerance, not a manufacturing one.

| Measurement | Driver z18 | Driven z36 |
|---|---|---|
| tooth thickness on pitch circle, error vs m*pi/2 | +1.19 um | +1.75 um |
| involute thickness, max error over 6 radii | 2.62 um | 2.38 um |
| teeth counted on pitch circle | 18 | 36 |
| STEP re-import volume, relative difference | 1.9e-14 | 2.3e-14 |
| mass vs E015 pitch-radius annulus | 0.973 | 0.991 |
| polar inertia vs annulus | 1.003 | 0.993 |

Meshing, 12 phases over one driver pitch, at nominal center distance 13.5 mm and +/-0.02 mm:

- Designed backlash (cq_gears backlash 0.1099, 0.020 mm thinner teeth; measured circumferential
  backlash 0.0371 mm): no common volume at any phase or center distance; per-flank normal gap
  within 1.9 um of (j_t cos(a))/2 + da sin(a) in all three cases.
- Zero backlash: the generated teeth are 1.2-1.75 um thicker than nominal, so at nominal center
  distance the solids overlap by up to 9.8e-4 mm^3 (reported, not gated, because the expected gap
  is inside the tolerance). Reducing the center distance by 0.02 mm produces interference as
  expected (1.4e-2 mm^3); increasing it opens a gap within 1.9 um of prediction.

Nominal contact ratio 1.611 (computed from standard geometry, not measured).

Limitations: the flank starts at max(base, dedendum) circle and the root is a circular arc (no
undercut model, no trochoidal fillet); checks are mid-width sections and sampled phases, not a
proof between samples. No strength, accuracy grade or manufacturing validation.
