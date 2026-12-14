# Roadmap traceability

Baseline [roadmap](ROADMAP.md) at `bcd2f58`, 2026-12-13. Stable IDs H01–H16 preserve the historical experiments. R17–R26 track strategic requirements, X denotes a minimum exit check and P denotes a continuing execution rule. V numbers reference experiments, so R20 can depend on V19. Append new records and retain failed predecessors.

Follow each V key in the [validation matrix](VALIDATION_MATRIX.md) for code, tests, measured results and artifact paths. The [capability matrix](CAPABILITY_MATRIX.md) and [profiles](EXECUTION_PROFILES.md) give the corresponding versions, dependencies and adoption decisions. L keys resolve in [known limitations](KNOWN_LIMITATIONS.md). A row without an experiment has no demonstrated result. Follow-up IDs identify dependencies or acceptance work. Historical file stems resolve to `mechforge/<stem>.py` and `tests/test_<stem>.py`.

Status applies to the scope in the evidence column. NOT_STARTED and REFERENCE_REVIEWED carry no implementation claim. IMPLEMENTED, EXECUTED and INTEGRATED describe delivery. INTERNALLY_VERIFIED and EXTERNALLY_VERIFIED describe comparisons. BLOCKED and REJECTED_WITH_EVIDENCE require a reason. PHYSICAL_VALIDATION_REQUIRED reserves real-world acceptance for measurement and review. COMPLETED requires all applicable obligations, including those beyond X. **Every strategic milestone remains open in this baseline.**

## Inherited obligations

[Experiment notes](EXPERIMENTS.md) supply historical results and examples. Keep these deterministic references available when introducing new backends.

| ID | Status | Evidence, implementation / tests | Remaining closure and destination |
|---|---|---|---|
| H01 | INTERNALLY_VERIFIED | fourbar, verify / fourbar, verify. 170 sweep comparisons, nine accepted | Exact acceptance across both branches, adversarial and external cases, source and failure manifests P02, R21a, R22c |
| H02 | EXECUTED | cad / cad. Four STEP angles, layered compound | Native joints, spacers, retainers, tolerances and independent geometry R18b–e, R25b |
| H03 | INTERNALLY_VERIFIED | dynamics / dynamics. Newton–Euler balance, energy and 360/720 refinement | Pin and spacer inertia, graph and forward extensions H08, H11, external peak convergence R19a–b |
| H04 | INTEGRATED | run / run, graph_run. Versioned requests, rejected designs, hashes and STEP | Bounded adapter, stderr and independent decision evaluation R24a–c |
| H05 | REFERENCE_REVIEWED | Structural and manufacturing agenda, later V19, V37 | Sourced material, loads, convergence, fatigue, tolerances, independent benchmark R20a–d, P04 |
| H06 | INTERNALLY_VERIFIED | architectures / architectures. Endpoint ratios select two architectures | Loaded CAD alternatives H10, more typed families R21a, published coverage R26b–c |
| H07 | EXECUTED | pipeline / pipeline. Exact filtering, pin bounds, CAD mass, nominal loads, 2/720 coarse passes | Multiple cases H09, robust common interfaces R21, physical pin support R18b, material R20c and independent R26 |
| H08 | INTERNALLY_VERIFIED | planar / planar. Four constraint types, 1,444 states | Generic outputs and grids H09, forward H11, multiple DOFs, contact, CAD and benchmark R18–19, R26 |
| H09 | EXECUTED | graph_search / graph_search, graph_run. Direct, geared and infeasible cases | CAD mass H10, point, angle and timing constraints, tolerances and composition R21, benchmark R26 and agent R24 |
| H10 | EXECUTED | compiler / compiler. Zero to two stages and infeasible case, proxy STEP | Typed branching V45, arbitrary motion R21, physical layout R18, forward H11, collision R19, structural R20, benchmark R26 |
| H11 | INTERNALLY_VERIFIED | forward / forward. One-DOF RK4 and energy refinement | Adaptive V17S, events, variable loads, multiple DOFs and acceptance R19, motor R23, physical P04 |
| H12 | EXECUTED | physical, actuation / physical. Synthetic motor, braking, RMS, startup and saturation | Multi-phase V38, rated hardware and layout R18, R20, thermal and electrical limits R23 |
| H13 | INTERNALLY_VERIFIED | shaft / shaft. Static loads and nominal capacity, 5 mm vs 4 mm mismatch | Coupling H14, mass and complete loads R18–19, fatigue, ratings, critical speed and FEM R20 |
| H14 | EXECUTED | stage / stage. 15 of 36 compatible, 5 mm bore | Physical fits, bearings and supports R18, inertia H15, losses, startup, structure and motor R19–20, R23 |
| H15 | EXECUTED | assembly, drivetrain / assembly. Equivalent annulus and shaft, 5 mm selected | CAD gears V36, full linkage and transient loads, bearing fits, structure and cross-checks R18–20 |
| H16 | INTERNALLY_VERIFIED | beam_fem / beam_fem. Euler–Bernoulli refinement, reaction and energy checks | Solid and shell convergence, published independent cases and external solver R20a–b |

## Strategic requirements and exits

| ID | Status | Scope and evidence | Acceptance still required or condition to preserve |
|---|---|---|---|
| R17a | INTEGRATED | backends, run / run, chrono. Versioned worker contract and optional probes V17 | Preserve typed capabilities, inputs, outputs, distinct unsupported, timeout, unavailable and failed statuses, stderr and resource budgets P02 |
| R17b | EXECUTED | V21 unit boundary, H08 local anchors and world wrenches | Exercise SI conversions, geometry units, axis and frame round trips on backend inputs and output, reject ambiguity L01 |
| R17c | INTEGRATED | H08, V45, V51, V52 planar IR to native and Chrono | Extend planar identities, mass, COM, inertia, frames, joints and loads with explicit geometry artifact lineage and cross-backend dimensions |
| R17d | EXTERNALLY_VERIFIED | V17S, V17, V23, V30, V44, E008/E015 family dynamics | Compare equivalent poses, speed, reactions, torque and energy under predeclared tolerances, retain L02 and L07 |
| R17e | REFERENCE_REVIEWED | V27 pinned skill, license and code audit | Keep advisory only, no bulk prompts, unsafe installers, keys or billing. Evaluate gains under R24c |
| R17X | EXTERNALLY_VERIFIED | V30 passes, historical backend absence superseded | Keep existing CLI usable without workers and preserve failure provenance |
| R18a | EXTERNALLY_VERIFIED | V18G, V18B, V29 gears and nominal components | Maintain CadQuery compatibility, separate rating claims and test zero-backlash and fused export failures L03 |
| R18b | EXECUTED | V53 axial layout of the E028 stage: gears, shafts and bearing pairs placed, local anchors and nominal fits recorded | Place retainers, spacers and supports; add sourced ratings and fit classes beyond nominal line-to-line |
| R18c | IMPLEMENTED | V28 parts and BOM, V53 per-part anchors | Require ID, ranges, revision, source, material, density, fit assumptions, rating provenance, local ports and geometry. Revisit PartCAD only for a demonstrated gap |
| R18d | EXECUTED | V36, V43 mass and force feedback, V53 offset shaft screens | Replace remaining shaft proxies and mid-span assumptions with layout, center distance and inertia. Re-evaluate shaft, motor and load limits for rejected and accepted alternatives |
| R18e | EXECUTED | V18G, V29, V34 part checks, V53 placed compound | Re-import one placed STEP, check units, transforms, counts, mass, COM, inertia and static intersections by intended contact class L03 |
| R18X | EXECUTED | V53 rejects the coplanar layout and accepts the staggered pair | Couple R18b–e for an existing stage, reject incompatible alternatives without relaxing gates. Retainers, housings and rated components stay outside the current scope |
| R19a | EXTERNALLY_VERIFIED | V44 prescribed and motor-driven comparisons | Use actual placed joints and masses, time-dependent cases, load reversals and complete linkage and shaft load paths R18 |
| R19b | INTERNALLY_VERIFIED | V38 native multi-phase startup and periodic cases | Compare transients, peaks, energy, load reversals and periodic convergence independently. State backlash, contact and loss assumptions L06 |
| R19c | EXECUTED | V22, V44 gear distance bounds, V54 linkage axial bounds and plate clearances | Broad and narrow checks for linkage, gears, supports and fixed parts. Bound between samples and compare critical poses to exact CAD L04 |
| R19d | REJECTED_WITH_EVIDENCE | V31 FCL CCD | Keep excluded. Require translation invariance and demonstrated contact detection before reconsideration |
| R19e | REFERENCE_REVIEWED | V26, V32 MuJoCo probes | Extend spatial and multi-DOF semantics only against a concrete requirement with references |
| R19X | NOT_STARTED | V44 gear interference negative case, V54 coplanar linkage rejection | Compare common assembly dynamics, disclose discrepancies and demonstrate full linkage clearance plus adverse cases R18b |
| R20a | EXTERNALLY_VERIFIED | H16, V19 solid convergence and balance | Add published benchmark, shell assessment and explicit geometry-to-mesh mapping, loaded faces, constraints, element type and raw regeneration L05 |
| R20b | EXTERNALLY_VERIFIED | V37 assembly-derived mesh load | Transfer R19 load cases with verified frames and units to placed part, distinguish discretization, model, boundary and singularity errors |
| R20c | BLOCKED | H13 nominal capacity only, L06 missing sources | Source grades, fatigue and duty data, bearing and gear ratings, tolerances, load factors and supported limits. Report insufficient inputs explicitly |
| R20d | EXTERNALLY_VERIFIED | V20, V28, V29 modes and whirl | Recheck actual supports and rotor inertia, assess scikit-fem only for an unmet reference need |
| R20X | EXTERNALLY_VERIFIED | V19 then V37 satisfy reference and derived load comparison | Keep nominal, FE and physical conclusions separate, retain R20a–d obligations |
| R21a | INTEGRATED | V45, V52 rotary branches, mixed yoke and slider, V61 four-bar rocker family | Add continuous-rotation shaft outputs, multiple-stage enumeration with rocker grid options and automatic topology choice |
| R21b | EXECUTED | H09, V45, V46, V50 stroke, frequency, mass, torque and nominal pressure | Reuse position, timing, trajectory, speed, acceleration, load, power, envelope, clearance and stiffness limits. Extend the coupled nominal screen to sourced ratings and additional assemblies |
| R21c | EXTERNALLY_VERIFIED | V24 mobility, sensitivity and sizing, V39 discrete Pareto loop | Compare mixed and discrete search against enumeration with declared objectives, hard limits, budgets, seeds, costs, front quality and all failures L08 |
| R21d | INTERNALLY_VERIFIED | V47, V48 SciPy COBYLA versus a discrete grid and a denser pressure check | Compare feasible sets and quality with small exact references, retain solver failures and independently recheck solutions |
| R21e | EXECUTED | V24, V49 assumed sensitivity ranges | Propagate sourced uncertainty and manufacturing tolerances, keep hypothetical ranges labeled |
| R21X | INTERNALLY_VERIFIED | V45 exhaustive variant, all feasible checked | Maintain every-candidate verification and report coverage and cost for extensions, no global claim outside the grid |
| R22a | REJECTED_WITH_EVIDENCE | V27 LInK license, checkpoint and CUDA burden | Require verified identity, data rights, runtime and supported mechanisms before any new evaluation |
| R22b | BLOCKED | V27 LinkD unavailable trained weights | Verify dataset, weights, license and actual inference, or pursue a separate native proposal generator |
| R22c | IMPLEMENTED | V60 typed-graph grammar (P1-P6) over the IR vocabulary, every generated design validated by ir.check, evaluated on the E045/E052 acceptance path | Separate proposals from topology, mobility, branch, singularity, path, load, clearance, manufacturing and independent acceptance checks. V61 and V67 add rocker and continuous rotary outputs. Additional families and robustness remain open |
| R22X | EXECUTED | V60 incremental coverage on a declared development case: 2 verified architectures where the baseline's space is empty | Predeclare development, held-out and infeasible curves, measure incremental quality or coverage against baselines, retain failures |
| R23a | EXTERNALLY_VERIFIED | V24 linear control, V33 and V41 mechanical model exchange | Investigate co-simulation drift, communication step, integration, coupling and stability L10 |
| R23b | EXECUTED | V55 Pololu screen, V56-V59 coupled transient and controller variants (kept failures), V62 speed rejection, V63 partial 62:1 screen, V65 shared envelope and coupled implicit integration | Couple electrical, mechanical and thermal limits, controller, saturation, startup, disturbance and energy balance with unit and step checks. Controller hardware beyond the declared proportional law remains |
| R23c | NOT_STARTED | Conditional hydraulics, pneumatics, fluids and electronics | Evaluate OpenFOAM or KiCad only against evidence of domain demand |
| R23X | EXECUTED | V55 static identities, V57 dynamic vs quasi-static at 0.19 %, V65 Radau/BDF agreement on the 35:1 scenario with sourced rotor inertia and assumed efficiency | Independently check one coupled system within explicit operating limits; physical measurements remain outside the project |
| R24a | INTEGRATED | H04, V40 local bounded MCP | Preserve isolation, allowlist, request, output, stderr, stop reasons, immutable hard constraints and no billing |
| R24b | EXECUTED | V68 locally authorized interactive Codex, failed proposal, bounded redesign, beam FEM and budget stop | Run additional cases and independent decision review |
| R24c | NOT_STARTED | R17e review only | Match assisted and unassisted held-out tasks, record provenance, retain only verified benefits in outcome or cost |
| R24X | EXECUTED | V40 scripted success and budget exhaustion | Preserve independently checked candidate and failure logs, disclose client type |
| R25a | EXECUTED | V28 report and BOM, V42 gear drawings, V58 placed-shaft drawing with sourced ISO 286 seat fits | Add stepped seat geometry for the declared fits, assembly instructions and traceable component sourcing R18 |
| R25b | EXECUTED | V25, V34 secondary readers | Assess editable FreeCAD drawings, defer build123d migration and PartCAD exchange pending identified need |
| R25c | EXECUTED | V35 headless rendering and V27 skill review | Verify scale, transforms and frame correspondence from STEP and solver trajectories to exploded views and animation |
| R25X | PARTIAL | V66 versioned plan, analyses, proxy STEP, BOM and report | Reproduce traceable dimensions, BOM, instructions, assumptions and unresolved items L11 |
| R26a | IMPLEMENTED | [Frozen protocol v1](BENCHMARK_PROTOCOL.md) | Version any changes before held-out execution |
| R26b | NOT_STARTED | No benchmark sources chosen | Register five independent distinct systems, authors, licenses, scope, missing data, acceptance and splits with at least three held out. Commit encodings before first run |
| R26c | IMPLEMENTED | Protocol runner with no selected sources or scores | Record verified coverage, violations, unsupported items, quality, runtime, evaluations, memory, reproducibility, independent evidence, human input and deliverables. Retain failures and use fresh cases after changes |
| R26X | PHYSICAL_VALIDATION_REQUIRED | L12, computational benchmark also pending | Report only supported scope. No per-case engine tailoring, silent assumptions, universal claims, safety or fabrication approval |

## Continuing controls

| ID | Status | Rule and check |
|---|---|---|
| P01 | INTEGRATED | H04, R17a. Keep requirements, semantics, candidate generation, acceptance and evidence in MechForge. Preserve analytical references and isolate optional algorithms behind replaceable processes. |
| P02 | IMPLEMENTED | run, backends / run, graph_run. Preserve versions, source hashes, exact requests, rejected candidates, thresholds, raw outputs, stderr, commands and time/resource limits. Check missing evidence explicitly L01, L05. |
| P03 | REFERENCE_REVIEWED | [Profiles](EXECUTION_PROFILES.md) and V27. Require executable value for adoption, review license and redistribution before packaging. Project license undecided. Focused local tests then relevant regressions, no new CI or paid APIs. |
| P04 | PHYSICAL_VALIDATION_REQUIRED | R18–20, R26X. Require complete assembly dynamics before structural acceptance, then materials, loads, tolerances, testing and qualified review. No autonomous fabrication. |
| P05 | IMPLEMENTED | R17, R18, R20 and R26a. Independent tool feasibility, skills review, geometry, reference FEM and source collection can proceed separately. A blocked dependency does not prevent unrelated work. |
