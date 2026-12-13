# E034: FreeCAD reads the E028 transmission STEP files

Status: EXECUTED. FreeCAD 26.3.0 reads the three E028 run2 STEP files (both gears and the 625
bearing with separate solids) with the same solid count, validity and volume as CadQuery, to
the last printed digit. Probe only; not wired into a MechForge task.

Tool: conda-forge `freecad` 2026.09.16 (reports version 26.3.0, LGPL-2.1-or-later) with OCCT 8.0.1,
micromamba env `mf-freecad` (3.3 GB), pinned in `environment-freecad.yml`. Used headless from Python
(`Part.Shape.read`); no GUI.

Gate, declared in `reread.py` before running: equal solid count and validity, total and per-solid
volume within 1e-6 relative.

| file | solids FreeCAD / CadQuery | valid | volume mm³ | relative difference |
|---|---|---|---|---|
| driven_z18.step | 1 / 1 | yes / yes | 169.7435 | 0 |
| driver_z36.step | 1 / 1 | yes / yes | 927.5300 | 0 |
| bearing_625.step | 14 / 14 | yes / yes | 681.2902 | 0 |

This is a weak independence check: FreeCAD and CadQuery both use OpenCASCADE (8.0.1 and 7.9.3), so
it shows the files open in a second common CAD program, not that the volumes are right. The E018
and E029 checks against closed-form values remain the accuracy evidence.

Two script fixes before the result, both about running FreeCAD from plain Python: the conda package
puts `FreeCAD.so` in the env's `lib` folder, and importing FreeCAD clears names in the calling
module, so the script runs inside a function.

Files: `reread.py`, `freecad.out.json`, `cadquery.out.json`, `compare.py`, `compare.out.json`.
