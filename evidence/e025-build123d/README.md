# E025 — build123d: independent STEP re-import of the E018 CAD files

build123d 0.14.0 needs OCP 8.0 (`cadquery-ocp-novtk 8.0.1.1.0`), while the cad profile runs
CadQuery 2.8.0 on OCP 7.9.3. The two cannot share an interpreter, so build123d has its own venv
(`requirements-cad-build123d.txt`, Python 3.13, 863 MB). License: Apache-2.0.

Status: EXECUTED as a probe, not wired into a MechForge task. It is a second reader (a newer
OpenCASCADE) for the STEP files that CadQuery wrote.

Command (from the repo root):

    <cad-build123d venv>/bin/python -I evidence/e025-build123d/step_interop.py $(find evidence/e018-cq-gears evidence/e018-cq-warehouse -name "*.step" | sort) > step_interop.out.json

`compare.json` puts each re-imported volume next to the volume CadQuery computed in memory before
export (from the E018 result files), with the E018 limit of 1e-9 relative.

| file | relative difference | valid solid |
|---|---|---|
| 4 gear STEP files (both E018 runs) | 9.2e-15 to 2.3e-14 | yes |
| nut_m5.step | 3.2e-13 | yes |
| screw_m5x16.step | 7.8e-14 | yes |
| bearing_625.step | 7.7e-2 | no |

The bearing reads as one invalid solid of 733.91 mm³ against 681.29 mm³ in memory, the same 7.7 %
that CadQuery's own re-import reported in E018. Two OpenCASCADE versions agree, so the fault is in
the written STEP file, not in CadQuery's reader. The bearing STEP stays unusable for volume, mass or
FEM until the export is fixed; its table dimensions (E018) are unaffected.
