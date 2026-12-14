# External tool integration status (2026-12-13)

For subsequent E046–E052 results see [IR synthesis](IR_SEARCH.md),
[the validation matrix](VALIDATION_MATRIX.md) and [development state](DEVELOPMENT_STATE.md).
The original tool table below describes the bcd2f58 baseline.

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
| PyChrono 10.0.0 | EXTERNALLY_VERIFIED with a declared substep policy | evidence/e017-chrono, evidence/e030-chrono-convergence | task `chrono_dynamics`: 13 planar cases (prescribed and torque-driven; 4 held out) against the native RK4 and planar solvers | 12/13 pass on pose, speed, acceleration, torque, reactions, work and energy | E017 at fixed 100 substeps: held-out loaded four-bar fails work and energy (1.14e-6 and 2.43e-6 J against 1e-6), kept as recorded. E030: a self-convergence substep policy, declared before 4 new held-out cases ran, passes all 6 cases with unchanged tolerances; the Chrono-only error estimate is not a bound (it underestimated one case 12x) |
| CQ Gears 0.62 (git e73874c) | EXTERNALLY_VERIFIED | evidence/e018-cq-gears | task `gear_cad`: 18/36, module 0.5 mm pair, 12 mesh phases, 3 centre distances, two backlash settings | tooth thickness within 2.6 µm of involute relations; STEP re-import within 2.3e-14; designed backlash pair clear at every phase | zero-backlash teeth are 1.2 to 1.75 µm thick, giving overlap at nominal centre distance (reported); CAD tolerance, not manufacturing |
| CQ Warehouse 0.8.0 (git a57bb7a) | EXTERNALLY_VERIFIED with separate bearing solids | evidence/e018-cq-warehouse, evidence/e029-bearing-step | task `components`: bearing 625, M5x16 screw, M5 nut | all table dimensions within 1e-4 mm; screw and nut STEP round-trip within 1e-13 | fused bearing 625 STEP re-imports invalid and 7.7 % too large (E018, kept); exported as 14 separate solids it re-imports valid within 1.4e-12 (E029), and FreeCAD reads it the same (E034). Ball grooves are a CAD proxy. Catalogue ratings withheld (table cites no source) |
| Gmsh 4.15.2 + CalculiX 2.24 | EXTERNALLY_VERIFIED | evidence/e019-gmsh-calculix | task `fem_solid`: 5 bar and shaft cases, 3 meshes each | largest error 0.73 % (cantilever tip deflection vs Timoshenko); equilibrium 8e-9 | raw FEM files (meshes, .frd) not committed for size, so `verify` lists them missing; first run's 6 failures kept. E037: E028 driven shaft under its mesh load (split solid, load on an internal face) within 0.23 % deflection and 0.37 % stress of Timoshenko; first E037 attempt crashed on a plane tolerance and is kept |
| ROSS 3.0.0 | EXTERNALLY_VERIFIED | evidence/e020-ross, evidence/e028-transmission, evidence/e029-bearing-step | task `rotor_modal`: plain shaft and Jeffcott rotor (L/d 30); E028 driven shaft (L/d 6) | slender cases within 0.53 % of closed form and native FE | on the L/d 6 shaft the gates against Euler-Bernoulli fail (2.96 %, 8.07 %; first E028 run, kept). Against a native Timoshenko FE reference (E029, checked against the exact Timoshenko root) ROSS agrees to 1.1e-12 at rest and 1.6e-9 in forward whirl. Pulls unused CoolProp and google-generativeai |

## Second priority

| tool | final status | evidence | result | open failures and limits |
|---|---|---|---|---|
| Pint 0.26.2 | EXECUTED | evidence/e021-pint | unit audit of every committed run: key-suffix grammar and boundary checks; all runs pass, injected unit slips caught by name in tests | audits names and boundaries; does not prove a solver's internal units |
| python-fcl 0.7.0.11 | EXECUTED (distance methods verified, CCD rejected) | evidence/e022-fcl, evidence/e031-fcl-ccd | task `collision_sweep`: 88/88 method checks pass; certified clearance lower bound between samples | FCL's own continuous collision is not used (`ccd_steps` 0): E031 shows its answer depends on where the scene sits (12, 1 or 0 false contacts for the same relative motion, and a real contact missed at 4 of 5 placements). BLOCKED upstream |
| SymPy 1.14.0 / PyDy 0.9.4 | EXTERNALLY_VERIFIED | evidence/e023-sympy-pydy | task `symbolic_crosscheck`: 43/43 checks against the native solvers | Kane's method gives NaN at the slider-crank start; a Lagrange-multiplier form is used there instead |

## Complementary tools

| tool | final status | evidence | result | open failures and limits |
|---|---|---|---|---|
| pymoo 0.6.2 | EXTERNALLY_VERIFIED | evidence/e024-optimization | NSGA-II on the stage grid: hypervolume 0.992 to 0.999 of the exact front over 5 seeds | about 1000 of 4160 designs evaluated per seed; no optimality claim. E039: inside the search loop (task `stage_moo`, evidence/e039-pymoo-loop) on 13 680 designs: 4 of 5 seeds reach 0.99, seed 14 reaches 0.9876 (fail, kept); about 9 % of the grid evaluated per seed |
| SALib 1.6.0 | EXTERNALLY_VERIFIED | evidence/e024-optimization | Sobol indices within 0.00041 (Ishigami) and 0.00018 (shaft) of exact values | uniform input ranges are assumed, not measured |
| OpenMDAO 3.45.2 | EXTERNALLY_VERIFIED | evidence/e024-optimization | shaft sizing 4.570913741 mm, 3.8e-16 from the closed form; check_partials 0.0 | one design variable |
| NetworkX 3.7 | EXTERNALLY_VERIFIED | evidence/e024-optimization | Grübler mobility equals the native Jacobian rank on 5 graphs | planar revolute and slider graphs only |
| python-control 0.10.2 | EXTERNALLY_VERIFIED | evidence/e024-optimization | PI closed-loop poles within 1e-9, step response within 2.2e-15 | linear model, no motor electrical or thermal model |
| build123d 0.14.0 | EXECUTED (probe) | evidence/e025-build123d | second STEP reader (OCP 8): 6 of 7 E018 files match within 3.2e-13 | not adopted: no CAD gap found; needs its own venv |
| MuJoCo 4.1.0 | EXTERNALLY_VERIFIED (probe, minimal coordinates) | evidence/e026-mujoco, evidence/e032-mujoco-tree | pendulum, four-bar and loaded four-bar against the native solver | E026 (all joints as soft constraints) fails, kept. E032 (tree hinges plus one loop closure, declared stiff closure setting) passes every gate; closure violation 9.7e-10 m against 1e-9 m leaves little margin. Revolute joints only; not a MechForge task |
| FMPy 0.3.32 | EXTERNALLY_VERIFIED (probe, model exchange) | evidence/e041-fmu | OpenModelica FMI 2.0 FMUs of the E033 rotor and pendulum run in FMPy (CVode): rotor 2.6e-10 rad/s from the closed form; pendulum within 1.7e-10 rad, 6.1e-9 rad/s and 9.7e-11 J of the native solver | building the Modelica Reference-FMUs from source was refused earlier and not retried; the owner then chose OpenModelica export. Co-simulation with the FMU's default solver is up to 5.7e-3 rad off (reported, not gated). No MechForge-to-FMU exporter |
| OpenModelica 1.27.2 / OMPython 4.1.0 | EXTERNALLY_VERIFIED (probe) | evidence/e033-openmodelica | rotor within 6.0e-11 rad/s of the closed form; pendulum within 1.1e-10 rad and 2.0e-10 J of the native solver | models written by hand, no MechForge exporter; compiles generated C with the system gcc |
| FreeCAD 26.3 | EXECUTED (probe) | evidence/e034-freecad | reads the E028 gears and bearing STEP with the same solids, validity and volumes as CadQuery | both use OpenCASCADE, so a weak independence check |
| PartCAD 0.10.43 | FEASIBILITY_CHECKED, not installed | EXECUTION_PROFILES.md | installable | telemetry, docker and remote package fetching, and no MechForge need shown |
| Blender (bpy 5.3.1) | EXECUTED (probe) | evidence/e035-blender | tessellated E028 gears closed, volumes within 3.3e-5 of the B-rep; pair rendered headless with Cycles on the CPU | cannot read STEP; Workbench and EEVEE need libEGL, absent here |

## External skills (evidence/e027-skills)

| repository (pinned commit) | license | final status | reason |
|---|---|---|---|
| BaratiLab/mechanical-engineering-skills (119b1a9) | MIT | EXECUTED as reference checks | bearing rating matches native exactly; von Mises matches within the skill's printed rounding |
| LinkD (linkage-synthesis skill in the repo above) | MIT | BLOCKED | kinematics match native to 1.8e-16 m; the trained model is not public |
| earthtojake/text-to-cad (644b13f) | MIT | REJECTED | curl-pipe-shell installer, analytics consent, a skill that places paid orders, MCP server |
| Valpatel/cad-agent (8fb5852) | MIT | REJECTED | evaluation needs paid model API keys; downloads parts from a supplier site with a browser bot |
| ahnobari/LInK (caff27e) | CC BY-NC-SA 4.0 | REJECTED | non-commercial license, CUDA 12.1 PyTorch, downloads checkpoints at run time |
| el4cteo/blender-skills (ab56338) | MIT | FEASIBILITY_CHECKED | read only; not needed for the E035 probe |

## Integrated pipeline (evidence/e028-transmission)

`python -m mechforge.transmission OUT` takes the E015 reduction stage from requirements to a stage
choice, CQ Gears STEP solids, a cq_warehouse bearing, a ROSS modal check of the driven shaft, an FCL
clearance sweep, a Pint audit, `bom.json` and `report.md`. In the first run (`run`) the bearing STEP
and the rotor gates fail, and the report says so. After E029 (separate bearing solids, Timoshenko
rotor reference) the second run (`run2`) passes all six steps. E036 feeds the CAD gear masses back into
the assembly screen: gear masses change by 1.3 % and 3.5 %, the decision does not. E043 (task `load_feedback`) puts the real mesh force and the rod pin, weight and inertia loads on both shafts: the crank shaft carries 14.5 % more than the mesh-only screen assumes, and 5 mm still passes (4 mm and 6 mm rejected). Loads are applied at mid-span because the axial layout is not defined. E044 runs that 5 mm assembly in Chrono (prescribed speed in both load cases and forward with the motor, all within the E017 rule) and rejects a centre distance 80 µm short for tooth interference with the certified sweep. In that run, the collision task's CCD gates were found to judge FCL CCD while it was off (E028's CCD 'agrees clear' had passed without CCD running); they are now skipped when `ccd_steps` is 0. No fatigue, gear
rating, fits, housing or material grades, and E037 gives the driven shaft's structural load case from the E028 stage (solid FEM).

E053 (task `axial_stage`, evidence/e053-layout) defines the axial layout that E043 was missing: the
gear midplane at z=0, the two bearing pairs at ±3 mm, and one STEP compound of the eight placed
parts. The coplanar layout is rejected on measured common volume (62.25 mm³ in each bearing pair,
limit 1e-6 mm³) and kept as evidence; the staggered layout passes all 28 pairwise checks and
re-imports 60 of 60 solids with relative volume error 4.04e-14. The gear is no longer at mid-span,
so both shaft screens are re-evaluated at the new stations with the original limits: 94.015 MPa and
9.765 µm (driver, 18 mm) and 73.943 MPa and 9.765 µm (driven, 12 mm), no failures. Fits are nominal
line-to-line, and no retainer, housing or rated catalogue part is modelled.

E054 (task `linkage_layout`, evidence/e054-linkage-layout) places the E043 linkage on the
driven shaft. The coplanar default, which is what the compiler's ideal model implies, is
rejected: the plates share the gear band and each other, with 889.646 mm³ of measured common
volume. The declared stacked layout (crank, rod and slider faces at 2.8, 6.4 and 10.0 mm
above the gear midplane) passes with zero common volume and a 0.6 mm certified axial lower
bound on every distance, above the declared 0.5 mm minimum. Pairs separated along z use that
separation as a pose-independent bound; only pairs sharing a band use exact solids, at every
6th of 72 poses. The lower free span is 6.5 mm wide, so the 11.2 mm stack fits only above the
gear, and the 3 mm of shaft past the bearing outer face is the only room a retainer would
have. Pins, keys, guides and retainers remain absent, so this is a static packaging check,
not an assembled mechanism.

E055 (task `electromech`, evidence/e055-electromech) replaces the illustrative motor records
with a sourced one: the Pololu #4742 37D gearmotor nameplate, cited and summarised with its
link. The standard DC line built from the published points reproduces the source's stated
12 W maximum within 1.2 %, and the stage demand from E043 passes at 14.75 % of stall current
(0.811 A) with 0.998 N·m available at 90 rpm; the doubled load is rejected on the
manufacturer's 25 % current recommendation, not on the torque line. This is a static screen:
no winding inductance, thermal rise or controller dynamics yet, so E023 stays open for a
coupled dynamic run.

E056 (evidence/e056-electrodrive) couples it dynamically through the verified startup solver:
the sourced motor direct-drives the E043 mechanism, the applied torque history becomes an
armature current history, and the steady tail is gated at the manufacturer's 25 % guideline
(23.7 %, passing) while the spin-up peak (69.8 %) is reported, not gated. The steady tail peak
agrees with an independent quasi-static prediction within 9.6 %. The declared 5 % speed band
fails at 9.6 % ripple - the P-controlled load reverses each revolution - and that failure is
kept: it is a finding about the naive controller, with the whole-revolution steady accounting
and a sourced rotor inertia recorded as the next methodological steps.

E057 (evidence/e057-electrodrive-rev) applies that declared methodological revision: steady
state over complete revolutions after the speed first reaches the target. The forward transient
and the quasi-static prediction now agree to 0.19 %, and the honest answer is that this motor
cannot hold the mechanism at 90 rpm inside its own 25 % current guideline (measured 25.80 %,
kept as a failure) nor inside a 5 % speed band (9.6 % ripple, kept). E056 is retained unedited
as the preserved first attempt. What remains for E023's exit is sourcing the rotor inertia,
a controller that meets the band, the thermal model and longer settled runs.

E059 (evidence/e059-electrodrive-controller) closes the controller question with three declared
variants over a 2.4 s run: a stiff proportional controller meets the 5 % speed band (90.99 rpm,
3 settled revolutions) but saturates at full stall current on every torque reversal and fails
the declared energy gate; a current-limited drive - implemented by capping the record's stall
torque at the guideline-equivalent torque, so the solver's envelope enforces the 25 % guideline
without touching the solver - holds the current exactly and proves the structural verdict: the
mechanism settles at 38 rpm against a 90 rpm target. The motor/load decision now belongs to the
owner: bigger motor, lighter mechanism, or a declared higher current fraction with sourced
thermal data.

E058 (task `shaft_drawing`, evidence/e058-shaft-drawing) closes the shaft-drawing gap that the
roadmap state recorded: the placed driven shaft is drawn to scale from the accepted E053
layout with its bearing seats, gear seat and the 39 / 30 / 5 / 5 / 18 / 2 mm dimension chain,
and the DXF is re-measured with ezdxf against the declared checks (bounding box, six seat
faces, dimension values, units, audit). The drawing says plainly that the modelled shaft has
no shoulders, keys or retention and that fits, tolerances and material are NOT SPECIFIED.
After the first run the seat fits were specified from a sourced standard: ISO 286-1/-2, band
3-6 mm, cross-checked against two published tables and internally consistent with IT6 = 8 µm
- bearing seats Ø5 k6 (5.001 / 5.009 mm), gear seat Ø5 h6 (4.992 / 5.000 mm) - while the
drawing states that realizing those fits needs stepped seats and shoulders the model lacks.

E060 (task `synthesis`, evidence/e060-synthesis) unblocks E022 without LInK or LinkD: a
typed-graph grammar over the IR port vocabulary generates stage chains up to depth 2 with
prefix sharing, validates all 49 generated architectures with `ir.check`, deduplicates
canonically over components and connections, and evaluates through the same measure/verify
acceptance path E045/E052 were verified with. On the declared development case (authored
in-project, explicitly not an E026 held-out case) it verifies two two-stage architectures for
a requirement the E045/E052 baseline cannot express at all - the baseline's declared space is
empty, because each of its output paths carries at most one stage and ratio 6 needs two. The
search reuses the IR's own physics: nothing in E060 re-derives kinematics or forces.

E061 (task `synthesis` on `examples/synthesis-rocker.json`, evidence/e061-synthesis-rocker)
adds the four-bar rocker family to the IR and the grammar: the rocker is a ground-pivoted link
driven through a coupler, with the assembly branch declared and the closed-form circle
intersection as the independent check. The solver and the closed form agree to pose 7.5e-13
and torque 1.3e-11 N·m, and the closed-form stroke (0.5895 rad) matches `mechforge.fourbar`'s
independently sampled estimate of the same linkage (0.590 rad). The grammar generates it as
production P7, so four-bar architectures are now inside the search space of E022.

E062 (task `electromech` on `examples/electromech-maxon.json`, evidence/e062-electromech-maxon)
resolves the motor/load decision the owner mandated: the substituted drive - maxon DCX 22 L
(18 V) with a GPX 22 UP 3-stage 111:1 gearhead, both with published data including rotor
inertia 9.82 g·cm² and thermal data 18.17 K/W / +125 °C max winding - meets every declared gate
on the unchanged E043 functional requirement. `electromech.reflect` refers the nameplate
through the gearhead (torque × ratio × efficiency, speed / ratio, rotor inertia × ratio²), so
E055-E059's screening and transient machinery run unchanged. The static screen passes at
0.307 A and 26.2 °C winding for the peak demand, and the coupled transient with the SOURCED
rotor inertia runs with no failures: 93.0 rpm, quasi-static agreement 0.07 %, adiabatic
transient winding 25.0 °C. The thermal model is a sourced steady-state plus adiabatic-transient
pair, and the energy gate now applies to the delivered (refined) trajectory - a declared
methodological revision recorded with its numbers. The Pololu record stays in evidence as the
documented structural incompatibility.

## Typed-port IR and search (evidence/e045-ir)

`mechforge/ir.py` (task `ir_search`): components with rotary, pin and linear ports, branching rotary
shafts, compiled to the planar graph. An exhaustive grid search over stage ratios, radii, rods and
axes, with every feasible candidate checked by closed-form kinematics and an energy-method torque
that does not use the constraint solver. Unseen three-output requirement: 54 evaluated, 2 feasible,
both verified (pose 6.8e-13, torque 5.1e-11 N·m). The grid fixes the radii, so this tests the IR and
the verification, not a hard search. No yoke, four-bar or rotary outputs in the IR yet.

## Drawings (evidence/e042-drawings)

`python -m mechforge.drawings OUT` writes a DXF profile and a dimensioned DXF drawing for each E028
gear and measures them back with ezdxf: profile area within 2.4e-5 of the CAD, tip within 1.1e-6 mm,
bore and dimensions exact. The first run showed dimension text 100 times too large while its checks
passed; it is kept, and a check on the shown text was added. Tolerances, fits and material are marked
NOT SPECIFIED; no shaft drawing, because the shaft was never modelled.

## Agent adapter (evidence/e040-agent-adapter)

`mechforge.agent_mcp` is a local MCP server over stdio with an allowlist, a run budget and a full
protocol log. A scripted client (not a language model) found the E014 stage at 5 mm, checked the
driven shaft with `beam_fem` (difference 8e-12), and under ten times the load stopped on budget
with no candidate. A run with a language-model agent is BLOCKED: nothing local is authorized.

## Benchmarks

Protocol v1 is frozen in [benchmark protocol](BENCHMARK_PROTOCOL.md). No source chosen, nothing run.

## Tests

Full suite with every profile installed (core, cad, dynamics, structural, optimization), 2026-12-13:
124 tests, all passed, 165.9 s on the Linux reference environment. On this Windows machine the same
suite is larger: the native dynamics and structural profiles add the Windows backend environment,
the E053 axial stage, the E054 linkage layout, the E055-E057 sourced motor experiments, the
E058 placed-shaft drawing, the E059 controller variants, the E060/E061 architecture grammar
and four-bar family, the E062 gearhead-limit rejection and the E063 re-dimensioned drive:
171 tests, all passed, no skips, 319.2 s on 2026-12-14.
