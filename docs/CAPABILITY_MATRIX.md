# Capability matrix

Snapshot at `bcd2f58`, 2026-12-13. Each decision applies only to the function in its row. The ID resolves to implementation, tests and limitations in the [validation matrix](VALIDATION_MATRIX.md). See [execution profiles](EXECUTION_PROFILES.md) for pinned environments, installation, licenses, dependencies, sizes and interpreter selection, [integration status](INTEGRATION_STATUS.md) for measured comparisons and [roadmap](ROADMAP.md) for candidate project links. This is an archive inventory. Run `python -m mechforge.backends` to check current profile availability, then execute the selected task and inspect its gates.

| Function | Tool and archived version | Adoption | Evidence and boundary |
|---|---|---|---|
| Reference mechanics and enumeration | Python 3.13.18, NumPy 2.3.5 | INTEGRATED | H01–H16, V45, ideal planar models |
| Typed transmission composition and horizon exchange | Python 3.13.14, NumPy 2.3.5, PyChrono 10.0.0 | INTEGRATED | [V77](../evidence/e077-transmission-horizons/), one-motor planar graphs with exact rational periods or finite real-valued rotary windows |
| Typed material identity and density exchange | NumPy, CadQuery, PyChrono, Gmsh and CalculiX | INTEGRATED | [V80](../evidence/e080-typed-materials/), declared homogeneous material records across inertias, CAD, BOM and nominal rod FEM |
| Adaptive dynamics | SciPy 1.17.0 | INTEGRATED | V17S full coordinates and V65 coupled Radau/BDF on reduced coordinates |
| Unit audit | Pint 0.26.2 | INTEGRATED | V21, suffixes and boundaries |
| Symbolic dynamics | SymPy 1.14.0, PyDy 0.9.4 | INTEGRATED | V23, formulation-specific singularity |
| Rigid-body solver | PyChrono 10.0.0 | INTEGRATED | V17, V30, V44, convergence required |
| Tree dynamics comparison | MuJoCo 4.1.0 | EXTERNALLY_VERIFIED | V26 failed, V32 probe only |
| CAD generation | CadQuery 2.8.0, OCP 7.9.3.1.1 | INTEGRATED | H02, H07, V28, nominal B-rep |
| Spur gear solids | CQ Gears 0.62 e73874c | INTEGRATED | V18G, V36, V43 |
| Standard part solids | CQ Warehouse 0.8.0 a57bb7a | INTEGRATED | V18B, V29, separate bearing solids |
| Clearance distance | python-fcl 0.7.0.11 | INTEGRATED | V22, V44, limited pair set |
| Functional clearance under bounded response | Python 3.13.14 | INTEGRATED | [V78](../evidence/e078-functional-clearance/), declared shared-frame feature bounds in standalone run task |
| Typed prismatic guide materialization | CadQuery 2.8.0, PyChrono 10.0.0 | INTEGRATED | [V81](../evidence/e081-linear-guides/), fixed rail solids and sampled load introduction for centered planar outputs |
| Typed spindle support materialization | CadQuery 2.8.0, PyChrono 10.0.0 | INTEGRATED | [V82](../evidence/e082-rotary-supports/), symmetric journal inertia and nominal sleeve fits for grounded rotary bodies |
| Common-frame support group clearance | CadQuery 2.8.0 | INTEGRATED | [V83](../evidence/e083-support-layout/), nominal continuous envelopes and measured collisions across materialized groups |
| Bounded axial support layout search | CadQuery 2.8.0 | INTEGRATED | [V84](../evidence/e084-support-search/), compactness among verified candidate placements within declared finite grids |
| Effective elastic support and tolerance envelope | Python 3.13.14, PyChrono comparison | INTEGRATED | [V85](../evidence/e085-support-response/), two-station quasistatic bounds from declared stiffness and forces |
| Continuous clearance of the typed package under declared deviations | CadQuery 2.8.0 | INTEGRATED | [V86](../evidence/e086-assembly-clearance/), moving bodies and fixed support hardware in a common frame |
| Moving revolute pin and bore materialization | CadQuery 2.8.0 | INTEGRATED | [V87](../evidence/e087-joint-pins/), measured mating geometry and bounded assembly clearance for declared joints |
| CAD joint mass feedback | CadQuery 2.8.0, PyChrono | INTEGRATED | [V88](../evidence/e088-detailed-dynamics/), COM reframing and replay with updated support loads |
| Nominal pin strength screening | CadQuery 2.8.0, Python | INTEGRATED | [V89](../evidence/e089-pin-strength/), detailed reaction transfer and sourced limits for a declared single-shear model |
| Continuous collision API | python-fcl 0.7.0.11 | REJECTED_WITH_EVIDENCE | V31, translation dependence |
| Solid elasticity | Gmsh 4.15.2, CalculiX 2.24 | INTEGRATED | V19, V37, simple boundary conditions |
| Rotor modes | ROSS 3.0.0 | INTEGRATED | V20, V28–29, beam assumptions matter |
| Discrete Pareto search | pymoo 0.6.2 | INTEGRATED | V24, V39, seed 14 fails |
| Sensitivity | SALib 1.6.0 | EXTERNALLY_VERIFIED | V24 reference cases only |
| Mobility | NetworkX 3.7 | EXTERNALLY_VERIFIED | V24 limited topology set |
| Sizing | OpenMDAO 3.45.2 | EXTERNALLY_VERIFIED | V24 single variable |
| Linear feedback | python-control 0.10.2 | EXTERNALLY_VERIFIED | V24 PI only |
| Equation simulation | OpenModelica 1.27.2, OMPython 4.1.0 profile | EXTERNALLY_VERIFIED | V33 omc probe, no OMPython adapter claim |
| Model exchange | FMI 2.0, FMPy 0.3.32 | EXTERNALLY_VERIFIED | V41 probe, co-simulation discrepancy open |
| Reference FMU build | Modelica Reference-FMUs e101bb5 | BLOCKED | execution profiles, build refused, V41 used OpenModelica export |
| STEP reader | build123d 0.14.0, OCP 8.0.1.1.0 | EXECUTED | V25, V29, separate environment required |
| STEP review | FreeCAD 26.3 | EXECUTED | V34, editable drawings unevaluated |
| Gear DXF | ezdxf | INTEGRATED | V42, version provenance limited to available CAD evidence |
| Headless mesh inspection | Blender bpy 5.3.1 | EXECUTED | V35 CPU probe |
| Component exchange | PartCAD 0.10.43 | REFERENCE_REVIEWED | telemetry, remote fetching and Docker dependencies deferred pending need |
| Agent transport | local MCP server | EXECUTED | V40 scripted and V68 interactive Codex |
| Requirements-to-Machine | local runner, CadQuery and Chrono | INTEGRATED | V66 single-output planar reciprocation and traceable proxy package |

## Advisory resources and unresolved candidates

All pinned reviews below use [V27](../evidence/e027-skills/). These decisions govern the reviewed revisions. Reassess changed sources, licenses, external actions and dependency costs before adoption.

| Resource | Decision | Scope |
|---|---|---|
| BaratiLab mechanical-engineering-skills 119b1a9 | EXECUTED | selected sizing references only |
| LinkD / linkage-synthesis 119b1a9 | BLOCKED | forward kinematics checked, trained generator unavailable |
| ahnobari/LInK caff27e | REJECTED_WITH_EVIDENCE | CC BY-NC-SA 4.0, CUDA stack and checkpoint downloads |
| earthtojake/text-to-cad 644b13f | REJECTED_WITH_EVIDENCE | remote installer, analytics and paid-order workflow |
| Valpatel/cad-agent 8fb5852 | REJECTED_WITH_EVIDENCE | paid keys and automated supplier access |
| el4cteo/blender-skills ab56338 | REFERENCE_REVIEWED | static review only |
| SciPy constrained synthesis | NOT_STARTED | dynamics success does not establish optimizer quality |
| scikit-fem | NOT_STARTED | optional independent benchmark if added value is demonstrated |
| OpenFOAM and KiCad | NOT_STARTED | conditional on a specific supported requirement |

Use [roadmap traceability](ROADMAP_TRACEABILITY.md) for outstanding engineering capabilities. A rejected dependency does not resolve its engineering requirement. Runtime, hardware, license details and profiling are incomplete for some early experiments. Treat missing values as unknown.
