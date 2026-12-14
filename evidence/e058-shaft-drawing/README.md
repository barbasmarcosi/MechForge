# E058 — dimensioned drawing of the placed driven shaft, 2026-12-13

E025's documented gap: the gears have DXF profiles and dimensioned drawings (E042) but the
shaft was never drawn, and the roadmap state says so. This experiment draws the driven shaft
exactly as the accepted E053 axial layout places it, from that layout's own committed report,
and re-measures the DXF with ezdxf independently of any CAD kernel.

## Source and declared checks

Source: `evidence/e053-layout/layout.json`, accepted (staggered) layout, driven side. The
shaft is one uniform cylinder, dia 5 mm, length 39 mm, centred 3 mm from the gear midplane;
bearing seats 5 mm wide centred at -12 mm and +18 mm (625 designation, recorded but unrated);
gear seat 4 mm wide at the midplane; shaft ends 2 mm past each bearing outer face.

Declared before the run, in `mechforge/shaft_drawing.py`: dimension agreement 1e-6 mm, shaft
outline bounding box 1e-6 mm, exactly six seat faces (two gear faces, four bearing faces),
drawing units mm (INSUNITS 4), and a clean ezdxf audit.

## Results

All declared checks pass: bounding box [-16.5, -2.5, 22.5, 2.5] mm, six seat lines at
-14.5 / -9.5 / -2 / 2 / 15.5 / 20.5 mm, dimension chain 39 / 30 / 5 / 5 / 18 / 2 mm (length,
bearing centre spacing, diameter, bearing width, midplane-to-upper-bearing offset, extension
past the outer bearing face), units mm, audit clean.

## What this drawing does not claim

- The modelled shaft is a uniform cylinder: no shoulders, keys, retainers or snap rings exist
  in the model, and the drawing must not imply them.
- Fits and tolerances are NOT SPECIFIED - no sourced data; the seats are the nominal
  line-to-line contacts the stage model uses.
- Material is NOT SPECIFIED (the screens assumed steel, 7850 kg/m³, E 200 GPa).
- Not for manufacture; needs engineering review.
