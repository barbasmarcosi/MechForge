# E035: Blender (bpy) reads tessellated E028 gears and renders the pair

Status: EXECUTED. Both gear meshes are closed (no non-manifold edges) and their volumes are within
3.3e-5 of the B-rep volumes, inside the declared 1e-3 gate. Blender renders the pair headless.
Probe only; not wired into a MechForge task.

Tool: `bpy` 5.3.1 from PyPI (Blender as a Python module; wheel metadata says GPL-3.0), Python 3.13 venv,
1.1 GB, pinned in `requirements-blender.txt`. Blender cannot read STEP, so CadQuery first
tessellates the E028 run2 gears to STL (linear 1e-3 mm, angular 0.05 rad; `export_stl.py`).

| gear | triangles | non-manifold edges | mesh volume mm³ | B-rep volume mm³ | relative difference |
|---|---|---|---|---|---|
| driver z36 | 15632 | 0 | 927.4994 | 927.5300 | 3.3e-5 |
| driven z18 | 17112 | 0 | 169.7407 | 169.7435 | 1.6e-5 |

The STL is an approximation of the solid, so its volume can only come close; the gap matches the
chordal error of the tessellation. `gear_pair.png` places the driven gear at the E028 centre
distance (13.5 mm) and mesh phase and renders it with Cycles on the CPU (16 samples). The picture
is for viewing only; it checks nothing about the mesh.

First render attempt: the Workbench engine aborted because the machine has no libEGL (stderr kept
in `blender.stderr.txt` is from the successful run). The script now uses Cycles on the CPU.

Files: `export_stl.py` (cad venv), `export.out.json` (STL files stay outside the repo; their
SHA-256 values are recorded, the paths are not), `blender_check.py` (bpy venv, `-I`; point it at an
`export.out.json` with real STL paths to rerun), `blender.out.json`, `gear_pair.png`.
