# Native Windows CAD and optimization profiles

Local reproduction on 2026-12-13, Windows 11 x86-64, Ryzen 9 8940HX, CPython 3.13.14,
uv 0.11.29 and Git 2.51.0.windows.1. The source baseline was `bcd2f58`. See
[execution profiles](EXECUTION_PROFILES.md) for licenses, upstream Linux versions and process boundaries.

## Create and exercise

Start in the repository root with Git, Python 3 and uv on PATH. The interpreter must be
able to create and remove temporary directories. In PowerShell run each command separately
and inspect `$LASTEXITCODE`. A successful installation alone does not pass the check.

```powershell
python tools/profiles.py create cad
python tools/profiles.py create optimization
```

Each command creates one virtual environment in `build/` and exercises it. Existing directories
are refused. Supply e.g. `--folder build/replay` for an independent installation, including after
a failed install. To rerun only the checks for already installed profiles use the same folder.

```powershell
python tools/profiles.py check cad
python tools/profiles.py check optimization
```

The helper sets only the requested MechForge profile in its child environment. It fails on
test errors, failures, skips, zero tests or a 900 s test process timeout. Installation time
and module discovery are outside the durations printed by unittest. There is no automatic
retry or relaxation of acceptance limits.

For the normal backend discovery and regression suite, set absolute paths because workers
start in temporary directories. The CAD interpreter also hosts the core for tests that
directly import CadQuery, Pint or SymPy.

```powershell
$env:MECHFORGE_PYTHON_CAD = (Resolve-Path build/cad/Scripts/python.exe).Path
$env:MECHFORGE_PYTHON_OPTIMIZATION = (Resolve-Path build/optimization/Scripts/python.exe).Path
build/cad/Scripts/python.exe -m mechforge.backends
build/cad/Scripts/python.exe -m unittest discover -s tests -v
```

## Version and validation boundaries

- CAD uses `requirements-external.txt`, `requirements-cad.txt`, `requirements-cad-tools.txt`
  and `constraints-cad-windows.txt` (transitive versions measured locally). OCP 7.9.3.1.1
  and CadQuery 2.8.0 match the Linux evidence. The component libraries use the existing
  Git revisions. PyDy 0.9.4 and python-fcl 0.7.0.11 follow the existing no-dependencies
  policy. FCL requires a platform wheel. The Linux wheel hash in the requirements comments
  does not identify a Windows wheel. No PyDy code generation was exercised.
- Optimization uses the complete `requirements-optimization.txt` pins in a separate environment.
  These recipes constrain versions. They do not guarantee byte-identical wheels or build tools.
- The first combined focused run had 21 passes and one CQ Gears skip in 114.319 s. The
  separate strict CAD check also skipped that integration and returned exit code 1. A later
  direct import and backend probe found CQ Gears 0.62. The initial cause was not established.
  A separate run of `tests.test_assembly` and `tests.test_cad` passed all six tests in 17.663 s.
- A concurrent discovery run had 17 `IVtkOCC_Shape` import errors. The installed OCP
  adapter catches exceptions during VTK import. To diagnose in a fresh process run
  `build/cad/Scripts/python.exe -I -c "import vtk; from OCP.IVtkOCC import IVtkOCC_Shape; import cadquery"`.
  A later successful import cannot explain the original exception.
- A clean replay of `create cad --folder build/replay` passed all 16 tests in 109.659 s,
  including gear geometry, separate bearing STEP solids, a mesh sweep, and symbolic
  cross-checks. Both installations had identical distribution name/version maps
  (54 CAD packages and 36 optimization packages, compared via `importlib.metadata`).
- A clean replay of `create optimization --folder build/replay` passed all six tests in
  40.830 s. This covers complementary reference comparisons and the interactive pymoo loop.
  It does not revisit or supersede the E039 seed 14 failure.
- The collision tests check the existing mesh sweep and its references. The E031 rejection
  of FCL continuous collision remains in force. These checks provide no material ratings,
  full assembly clearance guarantee or physical validation.
- PyChrono, ROSS, CalculiX, Gmsh and the other evaluation environments are outside these
  two recipes. Linux-specific Conda builds require a separate Linux setup.
