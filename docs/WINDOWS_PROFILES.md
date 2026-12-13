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
  two recipes. See the next section for the native Windows dynamics and structural profiles.

## Native Windows dynamics and structural profiles

Local installation on 2026-12-13, same machine, micromamba 2.10.0 (official `micromamba-win-64`
release binary, unsigned) and uv 0.11.29. The root prefix is `%USERPROFILE%\mamba`, outside
OneDrive, so several GB of environments are not synchronised. `environment-dynamics.yml` and
`environment-structural.yml` are Linux recipes and cannot be used unchanged.

```powershell
$env:MAMBA_ROOT_PREFIX = "$env:USERPROFILE\mamba"
micromamba create -y -n mf-dynamics -c projectchrono -c conda-forge python=3.12.16 pychrono=10.0.0 numpy=2.5.5 scipy=1.18.1
micromamba create -y -n mf-structural -c conda-forge python=3.12.16 calculix=2.24 numpy=2.5.5 scipy=1.18.1 pip
$env:USERPROFILE\mamba\envs\mf-structural\python.exe -m pip install gmsh==4.15.2 ross-rotordynamics==3.0.0
$env:USERPROFILE\mamba\envs\mf-structural\python.exe -m pip install --no-deps --force-reinstall scipy==1.18.1 scikit-learn==1.9.1
```

Resolved versions that matter for the evidence:

| env | package | Windows | Linux evidence | why it differs |
|---|---|---|---|---|
| mf-dynamics | pychrono 10.0.0 | `py312h418371c_1198` | `py312h98ab86c_1198` | the Linux build hash has no win-64 package; same version and build number |
| mf-structural | calculix 2.24 | `pl5321h7abefab_0` | conda-forge linux-64 | platform build |
| mf-structural | scipy 1.18.1 | PyPI wheel | conda-forge | conda-forge `_linalg_pythran` blocked by Application Control (below) |
| mf-structural | scikit-learn | 1.9.1 (PyPI) | 1.10.0, unpinned dependency of ccp-performance 0.5.3 | 1.10.0 `_argkmin_classmode` blocked by Application Control |

`micromamba list -n mf-structural` still shows the conda-forge scipy record; the files and
`scipy-1.18.1.dist-info` on disk are the PyPI wheel (installer `pip`). scikit-learn 1.9.1 is the
first version tried after 1.10.0; ROSS imports with it. It only enters through ccp's surrogate
module, which no MechForge worker calls.

Interpreter selection and PATH. On Windows, `MECHFORGE_ENV_ROOT` resolves profiles to
`envs\mf-<p>\python.exe`; Linux retains `envs/mf-<p>/bin/python`. Explicit
`MECHFORGE_PYTHON_<PROFILE>` values take precedence. Probes and both worker entry points
(`run_worker`, and the interactive `run_worker_loop` used for the pymoo job) prepend the
interpreter folder, then `Library\bin` and `Library\mingw-w64\bin` beneath that folder
on Windows, including each Library folder only if it exists. The inherited PATH follows
these entries; the parent environment is unchanged. No activation script or manual PATH
edits are needed for these profiles. The Library folders resolve these native dependencies:

- `mf-structural\Library\mingw-w64\bin`: `ccx.exe` needs the gfortran runtime there. Without it ccx
  exits with 0xC0000135 (DLL not found) and `fem_solid` reports `ccx_failed` on every mesh.
- `mf-dynamics\Library\bin`: PyChrono's `SDL2.dll` (sdl2-compat 2.32.56) loads `SDL3.dll` by name.
  Without it every Chrono worker opens a modal "Failed loading SDL3 library" dialog. The Chrono
  results were unaffected in the run where it happened, but the dialog waits for a person.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
$env:MECHFORGE_PYTHON_CAD = (Resolve-Path build/cad/Scripts/python.exe).Path
$env:MECHFORGE_PYTHON_OPTIMIZATION = (Resolve-Path build/optimization/Scripts/python.exe).Path
python -m mechforge.backends
build/cad/Scripts/python.exe -m unittest discover -s tests
```

Those three variables are the whole setup: dynamics and structural resolve through
`MECHFORGE_ENV_ROOT`, cad and optimization through their venv interpreters. Use a fresh
shell when replacing the previous `%USERPROFILE%\mamba\mechforge-env.ps1` workaround, so
its explicit dynamics/structural overrides and PATH edits are not inherited. The
workaround is no longer needed and can be deleted. The focused
`tests.test_backends_environment` tests use temporary directories and mocked process
execution; they do not require any installed backend profiles.

CoolProp output on Windows. ROSS imports ccp, which loads CoolProp; CoolProp prints a REFPROP
notice from its own C runtime. The fd 1 redirect in `backends.PROBE` and `workers/ross_rotor.py`
does not reach that runtime, which flushes the notice at process exit, after the JSON line. The
probe reported `ross` as unavailable (`JSONDecodeError`) until `backends.parse_stdout` accepted
one leading JSON object. Text after it is kept in the record as `stdout_trailing`; text before
it, or a non-object, is still an error (`tests/test_backends_stdout.py`). REFPROP itself is not
installed (NIST licence) and is not used: ccp switches to CoolProp's HEOS.

Result with only `MECHFORGE_ENV_ROOT` plus the cad and optimization interpreter variables set:
`python -m mechforge.backends` reports all seven backends available, with `ccx` resolved
inside `mf-structural\Library\bin` and no SDL3 dialog.
`build/cad/Scripts/python.exe -m unittest discover -s tests` ran 148 tests in 247.1 s: OK, no
skips, no failures. Before these two profiles it was 140 tests with 5 skips (Chrono, solid
FEM, ROSS). The count includes the uncommitted `tests/test_axial_stage.py` present in the
working tree at the time. The Chrono tests include the E030 substep policy case, and
`test_rotor_modal.WithRoss` runs ROSS against its references.

### Windows Application Control

This machine enforces an Application Control policy (Smart App Control or WDAC). It refuses some
unsigned native libraries with WinError 4551 ("Una directiva de Control de aplicaciones bloqueó
este archivo"). Nothing was done to bypass it. Blocked or not reproducible here:

| item | finding | status |
|---|---|---|
| conda-forge scipy 1.18.1 `_linalg_pythran` | blocked in both conda envs; PyPI wheel loads | replaced in mf-structural; mf-dynamics keeps it (the Chrono worker imports only pychrono and numpy) |
| scikit-learn 1.10.0 (PyPI) | `_argkmin_classmode` blocked, so ROSS failed to import | 1.9.1 used |
| MuJoCo 4.1.0 (`requirements-mujoco.txt`, uv venv) | bundled plugin DLL blocked at import | not usable |
| build123d 0.14.0 / cadquery-ocp-novtk 8.0.1.1.0 (`requirements-cad-build123d.txt`) | OCP extension blocked | not usable |
| FreeCAD 2026.09.16 (conda-forge, available for win-64) | `gdk-pixbuf` post-link script failed; transaction rolled back | not installed |
| OpenModelica 1.27.2 | no win-64 package on conda-forge; no C compiler on PATH | not attempted |
| FMPy 0.3.32 (`requirements-fmi.txt`) | imports | evaluation venv only |
| bpy 5.3.1 (`requirements-blender.txt`) | imports | evaluation venv only, nothing rendered |

The evaluation venvs are in `%USERPROFILE%\mamba\venvs\{mujoco,fmi,cad2,blender}`. Turning Smart
App Control off would remove the blocks, but on Windows 11 it cannot be turned back on without
reinstalling the system. That decision belongs to the machine owner.
