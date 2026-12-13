# E042: DXF profiles and dimensioned drawings of the E028 gears (roadmap E025)

Status: declared, not yet run.

## What runs

`python -m mechforge.drawings evidence/e042-drawings/run` (cad interpreter) reads the two gear STEP
files of `evidence/e028-transmission/run2` and writes, for each gear:

- `<gear>_profile.dxf`: the section of the solid at mid face width, exported by CadQuery (mm).
- `<gear>_drawing.dxf`: that profile, a side view with the bore as hidden lines, three dimensions
  (tip diameter, bore, face width) and a notes block.

Then `verify()` reads the DXF files again with ezdxf, without the CAD kernel, and measures them.

## Pass criteria (declared before the run)

For each gear:

1. The profile forms exactly two closed loops (outline and bore) with no open chains.
2. The net area of the profile (outline minus bore) matches the CAD volume divided by the face
   width within a relative 1e-4.
3. The largest profile radius gives the tip diameter of the E028 geometry check within 1e-3 mm.
4. The bore is one circle of the E028 bore diameter, within 1e-6 mm.
5. The drawing's three dimensions measure the tip diameter, bore and face width within 1e-9 mm.
6. The drawing contains every profile entity; ezdxf's audit finds no errors; both files are in mm.

## Smoke run before declaring

A first run in a temporary folder failed criterion 2 for the 18-tooth gear (1.18e-4). The cause was
the measurement, not the drawing: ezdxf turns a circle into four Bézier curves, which encloses about
2.8e-4 more area than the true circle. Both gears were off by the same 0.0055 mm², which is that bore
excess. The verifier now takes the bore's points from the circle itself. The tolerance was not changed.

## Not covered

- Tolerances, fits, surface finish, heat treatment and material grade. No sourced data exists in
  this project, so the drawings say "NOT SPECIFIED".
- Shafts: there is no shaft CAD. Its length, shoulders and keyway were never defined, so no shaft
  drawing is made.
- Tooth inspection data (span measurement, over-pins size) and a gear data table to a standard.
- These are preliminary drawings from a computational screen, not drawings for manufacture.
