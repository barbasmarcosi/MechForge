# External tool integration status (2026-12-13)

Statuses: PROPOSED, FEASIBILITY_CHECKED, INSTALLED, IMPLEMENTED, EXECUTED, EXTERNALLY_VERIFIED, BLOCKED,
REJECTED. EXTERNALLY_VERIFIED means the tool's output was compared with an independent reference
(closed form, another solver or the native MechForge solver) under tolerances fixed before the run, and
the comparison passed. It does not mean physical validation, and no design here is fit for manufacture.

Every row was PROPOSED at the start (docs/ROADMAP.md listed all of them as candidates; PyChrono was
recorded as unavailable in E017). Evidence folders are numbered by the order the work was done; they do
not follow the milestone numbers E017 to E026 in the roadmap. Versions and installs are in
[EXECUTION_PROFILES.md](EXECUTION_PROFILES.md).

## Priority tools

| tool | final status | evidence | what ran | result | open failures and limits |
|---|---|---|---|---|---|
| PyChrono 10.0.0 | EXECUTED (12 of 13 cross-checks pass) | evidence/e017-chrono | task `chrono_dynamics`: 13 planar cases (prescribed and torque-driven; 4 held out) against the native RK4 and planar solvers | 12/13 pass on pose, speed, acceleration, torque, reactions, work and energy | held-out loaded four-bar fails work and energy (1.14e-6 and 2.43e-6 J against 1e-6); first run's 3 failures kept with diagnosis |
| CQ Gears 0.62 (git e73874c) | EXTERNALLY_VERIFIED | evidence/e018-cq-gears | task `gear_cad`: 18/36, module 0.5 mm pair, 12 mesh phases, 3 centre distances, two backlash settings | tooth thickness within 2.6 µm of involute relations; STEP re-import within 2.3e-14; designed backlash pair clear at every phase | zero-backlash teeth are 1.2 to 1.75 µm thick, giving overlap at nominal centre distance (reported); CAD tolerance, not manufacturing |
| CQ Warehouse 0.8.0 (git a57bb7a) | EXECUTED (one check fails) | evidence/e018-cq-warehouse | task `components`: bearing 625, M5x16 screw, M5 nut | all table dimensions within 1e-4 mm; screw and nut STEP round-trip within 1e-13 | bearing 625 STEP re-imports as an invalid solid 7.7 % too large (733.9 vs 681.3 mm³), confirmed with OCP 8 in E025; catalogue ratings withheld (table cites no source) |
| Gmsh 4.15.2 + CalculiX 2.24 | EXTERNALLY_VERIFIED | evidence/e019-gmsh-calculix | task `fem_solid`: 5 bar and shaft cases, 3 meshes each | largest error 0.73 % (cantilever tip deflection vs Timoshenko); equilibrium 8e-9 | raw FEM files (meshes, .frd) not committed for size, so `verify` lists them missing; first run's 6 failures kept; no simply supported point-load case yet |
| ROSS 3.0.0 | EXTERNALLY_VERIFIED on slender rotors | evidence/e020-ross, evidence/e028-transmission | task `rotor_modal`: plain shaft and Jeffcott rotor (L/d 30); E028 driven shaft (L/d 6) | slender cases within 0.53 % of closed form and native FE | on the L/d 6 shaft the 1 % and 2 % gates against Euler-Bernoulli fail (2.96 %, 8.07 %); a diagnostic rerun attributes most of it to shear and gyroscopic terms. Pulls unused CoolProp and google-generativeai |

## Second priority

| tool | final status | evidence | result | open failures and limits |
|---|---|---|---|---|
| Pint 0.26.2 | EXECUTED | evidence/e021-pint | unit audit of every committed run: key-suffix grammar and boundary checks; all runs pass, injected unit slips caught by name in tests | audits names and boundaries; does not prove a solver's internal units |
| python-fcl 0.7.0.11 | EXECUTED (distance methods verified, CCD rejected) | evidence/e022-fcl | task `collision_sweep`: 88/88 method checks pass; certified clearance lower bound between samples | FCL's own continuous collision reports contacts that do not happen on 4 of 6 clear cases, so it is not used (`ccd_steps` 0) |
| SymPy 1.14.0 / PyDy 0.9.4 | EXTERNALLY_VERIFIED | evidence/e023-sympy-pydy | task `symbolic_crosscheck`: 43/43 checks against the native solvers | Kane's method gives NaN at the slider-crank start; a Lagrange-multiplier form is used there instead |

## Complementary tools

| tool | final status | evidence | result | open failures and limits |
|---|---|---|---|---|
| pymoo 0.6.2 | EXTERNALLY_VERIFIED | evidence/e024-optimization | NSGA-II on the stage grid: hypervolume 0.992 to 0.999 of the exact front over 5 seeds | about 1000 of 4160 designs evaluated per seed; no optimality claim |
| SALib 1.6.0 | EXTERNALLY_VERIFIED | evidence/e024-optimization | Sobol indices within 0.00041 (Ishigami) and 0.00018 (shaft) of exact values | uniform input ranges are assumed, not measured |
| OpenMDAO 3.45.2 | EXTERNALLY_VERIFIED | evidence/e024-optimization | shaft sizing 4.570913741 mm, 3.8e-16 from the closed form; check_partials 0.0 | one design variable |
| NetworkX 3.7 | EXTERNALLY_VERIFIED | evidence/e024-optimization | Grübler mobility equals the native Jacobian rank on 5 graphs | planar revolute and slider graphs only |
| python-control 0.10.2 | EXTERNALLY_VERIFIED | evidence/e024-optimization | PI closed-loop poles within 1e-9, step response within 2.2e-15 | linear model, no motor electrical or thermal model |
| build123d 0.14.0 | EXECUTED (probe) | evidence/e025-build123d | second STEP reader (OCP 8): 6 of 7 E018 files match within 3.2e-13 | not adopted: no CAD gap found; needs its own venv |
| MuJoCo 4.1.0 | EXECUTED, gates fail | evidence/e026-mujoco | planar pendulum and four-bar against the native solver | soft equality constraints: 2.5e-8 m violation and 5.3e-5 rad angle error against 1e-9 m and 1e-5 rad |
| FMPy 0.3.32 | INSTALLED; FMU execution BLOCKED | none | imports | building the Modelica Reference-FMUs from source was refused by this environment's safety check and not retried, so no FMU was obtained |
| OpenModelica 1.27.2 / OMPython 4.1.0 | FEASIBILITY_CHECKED | EXECUTION_PROFILES.md | installable from conda-forge | no model defined yet |
| FreeCAD 26.3 | FEASIBILITY_CHECKED | EXECUTION_PROFILES.md | installable from conda-forge | no need shown yet |
| PartCAD 0.10.43 | FEASIBILITY_CHECKED | EXECUTION_PROFILES.md | installable | telemetry, docker and remote package fetching; not installed |
| Blender (bpy 5.3.1) | FEASIBILITY_CHECKED | EXECUTION_PROFILES.md | wheel available | 408 MB; rendering left for later |

## External skills (evidence/e027-skills)

| repository (pinned commit) | license | final status | reason |
|---|---|---|---|
| BaratiLab/mechanical-engineering-skills (119b1a9) | MIT | EXECUTED as reference checks | bearing rating matches native exactly; von Mises matches within the skill's printed rounding |
| LinkD (linkage-synthesis skill in the repo above) | MIT | BLOCKED | kinematics match native to 1.8e-16 m; the trained model is not public |
| earthtojake/text-to-cad (644b13f) | MIT | REJECTED | curl-pipe-shell installer, analytics consent, a skill that places paid orders, MCP server |
| Valpatel/cad-agent (8fb5852) | MIT | REJECTED | evaluation needs paid model API keys; downloads parts from a supplier site with a browser bot |
| ahnobari/LInK (caff27e) | CC BY-NC-SA 4.0 | REJECTED | non-commercial license, CUDA 12.1 PyTorch, downloads checkpoints at run time |
| el4cteo/blender-skills (ab56338) | MIT | FEASIBILITY_CHECKED | read only; waits on the Blender decision |

## Integrated pipeline (evidence/e028-transmission)

`python -m mechforge.transmission OUT` takes the E015 reduction stage from requirements to a stage
choice, CQ Gears STEP solids, a cq_warehouse bearing, a ROSS modal check of the driven shaft, an FCL
clearance sweep, a Pint audit, `bom.json` and `report.md`. Gears, clearance and units pass; the bearing
STEP and the rotor gates fail, and the report says so. No fatigue, gear rating, fits, housing or material
grades.

## Tests

Full suite with every profile installed (core, cad, dynamics, structural, optimization), 2026-12-13: 104 tests, all passed, none skipped, 134.5 s (`python -m unittest discover -s tests`).
