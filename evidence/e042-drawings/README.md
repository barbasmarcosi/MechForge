# E042: DXF profiles and dimensioned drawings of the E028 gears (roadmap E025)

Status: run twice. The first run (`run.first-attempt`) passed all declared checks, yet its drawings showed every dimension 100 times too large. Fixed and rerun (`run`), with a seventh check added; all pass.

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

## First run (`run.first-attempt`)

All six declared checks passed (`verify.json`), but the PNG preview showed the dimensions as 1900,
500 and 400 instead of 19, 5 and 4. ezdxf's default dimension style assumes metres and shows
centimetres (`dimlfac` 100). The measured value of each dimension was right; only the text shown
was wrong, and no declared check read that text. `verify-added-text-check.json` is the same run
checked with the added criterion 7, which fails for both gears.

Added after that run: **7. The text each dimension shows equals the expected value within 5e-4 mm.**

## Results (`run/verify.json`)

| gear | profile entities | area vs CAD | tip | bore | dimensions shown | checks |
|---|---|---|---|---|---|---|
| driver_z36 | 145 | 4.3e-06 | 3.3e-07 mm | 5 mm | 4, 5, 19 | pass |
| driven_z18 | 73 | 2.4e-05 | 1.1e-06 mm | 5 mm | 4, 5, 10 | pass |

`run/*_drawing.png` are previews rendered by `preview.py` (for viewing, not a check).

## Not covered

- Tolerances, fits, surface finish, heat treatment and material grade. No sourced data exists in
  this project, so the drawings say "NOT SPECIFIED".
- Shafts: there is no shaft CAD. Its length, shoulders and keyway were never defined, so no shaft
  drawing is made.
- Tooth inspection data (span measurement, over-pins size) and a gear data table to a standard.
- These are preliminary drawings from a computational screen, not drawings for manufacture.
