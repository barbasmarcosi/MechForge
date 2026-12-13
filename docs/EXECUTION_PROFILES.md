# Execution profiles

For the Windows and WSL2 replay see [Windows profiles](WINDOWS_PROFILES.md)
and [development state](DEVELOPMENT_STATE.md). The Linux structural worker
needed additional GLU and Xft libraries on the minimal Ubuntu installation.

The core (`mechforge/` without optional tools) needs Python 3, NumPy and SciPy only. Every external tool
runs in its own interpreter, a "profile", as a JSON stdin/stdout worker started with `python -I`
(`mechforge/backends.py`). Workers import nothing from MechForge; the manifest of each run records the
worker's SHA-256, the profile interpreter and the tool versions the worker reported.

Interpreter lookup for profile `<p>`: `MECHFORGE_PYTHON_<P>` if set, else
`$MECHFORGE_ENV_ROOT/envs/mf-<p>/bin/python`, or `envs\mf-<p>\python.exe` on Windows. Workers get
the interpreter folder on PATH, plus the existing conda `Library\bin` and
`Library\mingw-w64\bin` folders on Windows; no activation is needed. A missing profile gives the
typed status `unavailable`; the CLI tasks that do not need it keep working.
`python -m mechforge.backends` prints what is available.

Versions below are the ones the committed evidence was produced with (Linux x86-64, 2026-12-13).

| profile | interpreter | tools (exact versions) | licenses | install | size |
|---|---|---|---|---|---|
| core | venv, Python 3.13.18 | numpy 2.3.5, scipy 1.17.0, sympy 1.14.0, Pint 0.26.2, pydy 0.9.4 | BSD-3, BSD-3, BSD-3, BSD-3, BSD-3 | `requirements-external.txt`, then `pip install Pint==0.26.2 sympy==1.14.0` and `pip install --no-deps packaging pydy==0.9.4` | 318 MB |
| cad | venv, Python 3.13.18 | cadquery 2.8.0, cadquery-ocp 7.9.3.1.1, cq_gears 0.62 (git e73874c), cq_warehouse 0.8.0 (git a57bb7a), python-fcl 0.7.0.11, Pint 0.26.2, sympy 1.14.0, pydy 0.9.4 | Apache-2.0 (CadQuery, OCP, cq_gears, cq_warehouse), BSD (python-fcl with bundled FCL, libccd, octomap) | `requirements-cad.txt`, then `requirements-cad-tools.txt` and its `--no-deps` line | 1.9 GB |
| dynamics | micromamba env `mf-dynamics`, Python 3.12.16 | pychrono 10.0.0 (projectchrono build py312h98ab86c_1198), numpy 2.5.5, scipy 1.18.1 | BSD-3 | `micromamba create -n mf-dynamics -f environment-dynamics.yml` | 5.5 GB |
| structural | micromamba env `mf-structural`, Python 3.12.16 | calculix 2.24 (`ccx`), gmsh 4.15.2, ross-rotordynamics 3.0.0, numpy 2.5.5, scipy 1.18.1 | GPL-2.0-or-later (CalculiX, Gmsh), Apache-2.0 (ROSS) | `micromamba create -n mf-structural -f environment-structural.yml` | 1.2 GB |
| optimization | venv, Python 3.13.18 | pymoo 0.6.2, SALib 1.6.0, openmdao 3.45.2, networkx 3.7, control 0.10.2 | Apache-2.0 (pymoo, OpenMDAO), MIT (SALib), BSD-3 (NetworkX, control); moocore (pulled by pymoo) LGPL-2.1+ | `pip install -r requirements-optimization.txt` | 521 MB |

Evaluation venvs, not used by any run task:

| venv | tools | license | install | size | why it exists |
|---|---|---|---|---|---|
| cad2 | build123d 0.14.0, cadquery-ocp-novtk 8.0.1.1.0 | Apache-2.0 | `requirements-cad-build123d.txt` | 863 MB | E025 STEP interoperability check; needs a newer OCP than CadQuery 2.8.0, so it cannot share the cad venv |
| mujoco | mujoco 4.1.0 | Apache-2.0 | `requirements-mujoco.txt` | 173 MB | E026 planar comparison |
| fmi | FMPy 0.3.32 | BSD-2-Clause | `requirements-fmi.txt` | 210 MB | feasibility only; no FMU has been executed |
| blender | bpy 5.3.1 (Python 3.13) | GPL-3.0 (wheel metadata) | `requirements-blender.txt` | 1.1 GB | E035 mesh check and headless render (Cycles on the CPU; Workbench and EEVEE need libEGL) |

Probe micromamba envs (not MechForge task profiles):

| env | tools | license | install | size | why it exists |
|---|---|---|---|---|---|
| mf-modelica | OpenModelica 1.27.2 (omc), OMPython 4.1.0 | OSMC-PL (GPL family) | `environment-modelica.yml`; omc needs a C compiler, E033 used the system gcc 13.3 | 2.6 GB | E033 rotor and pendulum |
| mf-freecad | FreeCAD 26.3.0 (conda package 2026.09.16), OCCT 8.0.1 | LGPL-2.1-or-later | `environment-freecad.yml` | 3.3 GB | E034 STEP reread, headless |

Running the evidence and tests with every profile (paths as on the machine that produced the evidence):

    MECHFORGE_PYTHON_CAD=/home/claude/venvs/cad/bin/python \
    MECHFORGE_PYTHON_OPTIMIZATION=/home/claude/venvs/optimization/bin/python \
    MECHFORGE_ENV_ROOT=/home/claude/mamba \
    /home/claude/venvs/cad/bin/python -m unittest discover -s tests

Tests for a profile that is not installed are skipped, not failed.

## Audit notes

- Nothing here calls a paid service or needs an API key; no CI was added.
- ROSS 3.0.0 installs `ccp-performance`, which pulls CoolProp, ctREFPROP and `google-generativeai`.
  None is used and no key is configured. CoolProp prints to stdout at import, so workers run in an empty
  temporary directory and the ROSS worker sends that output to stderr (evidence/e020-ross). On Windows the
  notice bypasses that redirect and arrives after the JSON; `backends.parse_stdout` keeps it as `stdout_trailing`
  ([Windows profiles](WINDOWS_PROFILES.md#native-windows-dynamics-and-structural-profiles)).
- python-fcl and pydy are installed with `--no-deps` after reading their metadata and sources
  (evidence/e022-fcl, evidence/e023-sympy-pydy). Hashes are in `requirements-cad-tools.txt`.
- Gmsh and CalculiX are GPL. They run as separate processes and are not vendored; anyone who
  redistributes a bundle with them must meet the GPL. The project's own license is still undecided.

## Checked but not installed

| tool | version found | license | finding | status |
|---|---|---|---|---|
| PartCAD | 0.10.43 (PyPI) | Apache-2.0 | depends on sentry-sdk telemetry (can be turned off with `PC_TELEMETRY_TYPE=none`), docker, mcp and pygit2, and fetches remote packages; not installed until a catalogue need is shown | FEASIBILITY_CHECKED |
| Modelica Reference-FMUs | git e101bb5 | BSD-type | building them from source with cmake was refused by this environment's automatic safety check; not retried | BLOCKED |
