# Roadmap

## Platform, reference cases and physical validation

This section sets the execution order. The milestone ledger below retains the
original obligations and evidence. A reference-case limitation can motivate a
platform requirement with its own acceptance test and scope.

### Level A — Reusable platform

| Block | Priority | Exit evidence |
|---|---|---|
| B. Semantic core and synthesis | P0 | Typed ports and composable signed transmission ratios feed native and independent models. Exact ratios have a bounded common-period calculation. Aperiodic cases declare their own horizon. Architecture discovery starts from functional constraints, records rejected candidates and preserves provenance through conversion. |
| C. Physical materialization | P0 | Rules map typed components and joints to parameterized physical parts, interfaces, supports, CAD, inertias and load application geometry. At least two development configurations exercise the same rules. |
| D. Orchestration and scientific exchange | P0 | Applicable checks follow declared requirements. An unresolved mandatory check blocks integrated acceptance. Solver artifacts retain component identity, units, frames, geometry, loads, boundary conditions, provenance, and uncertainty. |
| E. Families and physics | P1 | Add reusable primitives, including spatial motion and multiple degrees of freedom, and declare support by executable acceptance scope. Incorporate sourced material and catalog properties, life and strength models, control, fit, continuous clearance and assembly where required. |
| F. Agent and deliverables | P1 | Matched deterministic and assisted runs quantify the agent's contribution, failed attempts and budget use. Graph-linked packages derive drawings, BOM, assembly instructions and verification evidence from shared data. |
| G. Independent acceptance | P0 acceptance | Execute the frozen E026 protocol on five independently selected requirements, including at least three held out. Retain failed candidates and measure resource use, coverage and violations against preregistered criteria. Source selection belongs to the owner or independent evaluator. |

Platform changes use versioned declarative inputs with units and assumptions.
Verify reusable capabilities on two distinct development configurations when
practical. The platform takes case data through its contracts; experiment paths
and component names belong in case data or experiment adapters.

E077 supplies the Block B transmission and horizon contract. Its rational
branch and finite real-valued rotary references pass the existing machine
gates. Spatial composition, multi-input graphs and physical materialization
remain open. [E077 evidence](../evidence/e077-transmission-horizons/)

E078 supplies a local versioned interface-gap check for paired feature
envelopes. The E076 reference still requires sourced coupled support response.
Materialization must supply the feature-to-surface and load-response provenance
before the verifier can act as an integrated physical gate.
[E078 evidence](../evidence/e078-functional-clearance/)

E080 carries material identity and density from typed components into
inertias, CAD, the BOM and the structural gate. It establishes a shared
data path for subsequent hardware materialization and catalog work.
[E080 evidence](../evidence/e080-typed-materials/)

E081 materializes centered prismatic guides with re-imported rail solids,
a continuous nominal local gap check and matched ideal reaction resultants.
The rod-driven slider and angled yoke share the same recipe.
[E081 evidence](../evidence/e081-linear-guides/)

E082 materializes coaxial spindle supports for grounded typed rotary bodies.
The journals contribute to the same inertias in native dynamics, Chrono
and re-imported STEP. Sleeves carry nominal fit and sourced load records.
[E082 evidence](../evidence/e082-rotary-supports/)

E083 composes guides and spindle supports in a common placement frame.
The required layout gate accepts a conservative continuous clearance bound
and retains actual assembled-pose interference as distinct evidence.
[E083 evidence](../evidence/e083-support-layout/)

E084 makes support placement a bounded redesign decision within the
machine flow. It retains candidate geometry across verified, failed and
unresolved layouts. [E084 evidence](../evidence/e084-support-search/)

E085 adds sourced stiffness and tolerance inputs for axial guide and
spindle support models. E086 conditions continuous separation on these
response bounds and declared deviations for the other packaged bodies.
Every exported typed solid and every support part participates. Actual
support response and additional materialized components remain open.
[E085 evidence](../evidence/e085-support-response/) · [E086 evidence](../evidence/e086-assembly-clearance/)

E087 materializes selected moving revolute joints as a cylindrical pin
and two drilled plates. The assembly gate checks both bore fits and
the pin's swept envelope against the remaining hardware. The detailed
joint geometry follows the rigid-body solve. [E087 evidence](../evidence/e087-joint-pins/)

E088 replays the dynamics with measured mass properties from detailed
plates and pins, keeps the joint locations fixed and rechecks support
loads using the updated model. [E088 evidence](../evidence/e088-detailed-dynamics/)

E089 carries the detailed reactions into a preliminary pin strength gate.
It checks nominal shear, bending and projected bore pressure against
declared limits. Retention capacity and fatigue remain open.
[E089 evidence](../evidence/e089-pin-strength/)

E090 discovers slider and yoke architectures from functional reciprocating
requirements. Mandatory rod and pin topology reaches synthesis before
selection. The example machines carry the selected architecture through
the applicable existing checks. [E090 evidence](../evidence/e090-architecture-discovery/)

E091 materializes the slotted converter pin. It checks the re-imported slot
faces across the analytic pin travel and carries the pin inertia into the
detailed dynamics replay. [E091 evidence](../evidence/e091-slot-pin/)

E092 can select a ranked typed candidate after its entire verification chain.
It retains unsuccessful attempts and reports budget exhaustion with an empty
winner when compatible finalists remain untested.
[E092 evidence](../evidence/e092-complete-candidate-search/)

### Level B — Bounded reference cases

| Reference | Scope and exit |
|---|---|
| E073–E076 transmission | Preserve the stepped shaft, nominal axial path, rejected orders and bore/center comparison as development evidence. Retain 13.520 mm as a conditional computational candidate. Reuse this data for a relative-pose and functional-clearance verifier once compatible support and load evidence exists. Represent fit, torque transfer, axial retention, installation and durability through Level A interfaces and verify reuse on a second configuration. |
| E066–E072 reciprocating and typed planar machines | Preserve the existing synthesis, CAD, dynamics, loads and FEM comparisons. Use the examples to test interchangeable materialization rules, explicit check applicability and artifact consistency. Their attained fidelity and required follow-up remain in the validation matrix. |
| Further development references | Select by the capability exercised, such as spatial joints, independent inputs or load paths with compliant support. Freeze the units, applicable gates and scope before running. Reserve E026 for the independent protocol. |

### Level C — Physical and manufacturing validation

For a specific machine, record sourced materials and parts, calibrated loads,
inspection and assembly procedures, prototype measurements, fatigue or endurance
tests, and any applicable qualified review. E076 still requires manufactured-fit,
retention, alignment-under-load and assembly evidence for this level. Level A
closure uses computational evidence within its declared scope. Physical and
manufacturing acceptance has its own evidence and authority.

## E001 — Four-bar kinematic synthesis (initial local experiment)
- JSON requirements, analytical full-rotation feasibility and transmission-angle bound; sampled oscillation sweep; discrete exhaustive search and tests.
- Closed-form extrema independently cross-checked on the initial grid (170 designs, no acceptance disagreements). Next: promote exact constraints to synthesis acceptance, both assembly branches, adversarial cases and external solver. Record provenance, failures and solver version in reproducible experiment manifests.

## E002 — CAD generation (initial STEP roundtrip verified)
- CadQuery 2.8.0 selected because it was available in the local execution environment. Parametric Python source and STEP export; static compound with four separated layers, not a constrained CAD assembly.
- E007 adds cylindrical pins, ideal capsule clearance over the cycle, CAD mass properties and static eight-solid overlap/STEP checks. Next: native CAD joints, spacers and retainers, tolerances and independent geometry validation. Evaluate FreeCAD if useful.

## E003 — Multibody verification
- Initial prescribed-speed inverse dynamics implemented with NumPy: analytical loop derivatives, three planar rigid bodies, four ideal revolute joints, Newton–Euler balance, gravity and output damping. Power and finite-difference checks run locally; 360/720 sample refinement test passed.
- E007 uses CAD-derived plate mass and inertia and an external signed rocker torque in inverse dynamics. Next: pin/spacer mass, general joint graph, external Project Chrono comparison (not available in current runtime), forward dynamics and sampled peak convergence.

## E004 — Agent loop
- Versioned local execution CLI implemented for eleven tasks (including assembly_screen and beam_fem); preserves request, complete candidate result, source/artifact SHA-256 manifest and STEP when applicable. Integrity verification and three local runs tested. See docs/AGENT_INTERFACE.md. E008/E009 tasks preserve solver source hashes and case evidence; four new run artifacts locally verified.
- Next: actual Codex/MCP adapter, bounded iterative revisions, stderr retention and independent evaluation of agent decisions. No API or paid execution required for the deterministic kernel. MCP is an optional adapter, not a prerequisite.

## E005 — Structural and manufacturing checks
- Evaluate CalculiX, material provenance, convergence, load cases, fatigue, tolerances and component sourcing. Validate against independent benchmarks. Physical review required before fabrication.

## E006 — Architecture synthesis
- Initial architecture selector for centered slider-crank versus Scotch yoke, with common linear-motion requirements and exact endpoint acceleration ratio. Two test specs select distinct architectures; sampled peak checks and finite differences verified.
- Next: CAD and loaded dynamic models for these architectures, additional mechanisms, common typed representation, published engineering benchmarks and explicit coverage/failure rates.

## E007 — Integrated design search (first end-to-end experiment)
- Exact crank-rocker constraint filtering, bounded dimensional grid, CAD mass/inertia, Newton–Euler loads, conservative ideal pin clearance, nominal bearing/shear screens, mass ranking, selected-candidate refinement and STEP output implemented.
- 720 candidates, 2 coarse passes in the example with a 0.08 N·m torque limit. No global optimum guarantee. Full candidate log generated by CLI; checked-in summary.
- Next: multiple load cases, topology-independent interface, robust limits, real material data, physical pin support and independent benchmarks.

## E008 — Composable planar mechanism representation
- Four reusable ideal constraint types; generic scaled Newton continuation, analytic Jacobians and acceleration bias, inverse dynamics. Four graph examples, including composition of angular transmission and Scotch yoke. Six local tests against closed-form geometry/kinematics, energy differences and invalid graphs.
- Next: generic output constraints and dimensional search over graph templates, multiple operating cases, multi-DOF/forward dynamics, contact, actual CAD mapping and external benchmark. No claim of universal graph synthesis.

## E009 — Multi-case graph synthesis
- Generic bounded affine parameter grids, common output metrics and multiple load/speed cases. Mass/torque ranking, candidate rejection evidence and doubled-resolution winner checks.
- Direct and ideal geared Scotch yoke example selects different graphs under different speed constraints; infeasible loaded case returns no candidate.
- Next: CAD-derived parameter-dependent mass/inertia, robust tolerance distributions, output point/angle and timing requirements, graph composition/search beyond provided templates, external benchmarks and agent integration.

## E010 — Mechanical component-chain compiler
- Compose up to two ideal angular-ratio stages and terminal yoke/slider-crank; compile geometry-dependent masses/inertias and graph incidence, solve multiple cases, refine selected candidate and export proxy STEP parts.
- Four 12-candidate demonstration requests executed, selecting 0/1/2 stages and rejecting an infeasible torque case. Six new tests passed plus eleven previous graph tests.
- Next: general typed ports and branching composition, physically realizable gear/shaft/support layouts, arbitrary motion outputs, forward dynamics, collision and structural verification, independent benchmarks.

## E011 — Torque-driven forward dynamics
- Reduced-coordinate one-DOF dynamics with prescribed motor torque and damping, RK4 trajectories and work/energy diagnostic. Five tests passed including analytical references and refinement. Integrated forward_graph run task.
- Next: adaptive integration/event detection, motor curves and control, time-dependent loads, multiple DOFs, physical validation and integration as a design acceptance gate.

## E012 — Preliminary transmission and actuator gate
- Opt-in integrated gate: geometric spur gear pair search and ideal stage force extraction, motor motoring/braking/RMS envelope, explicit rotor inertia, saturated speed controller and short startup checks with temporal refinement.
- Synthetic example selected 36/18 teeth, 0.5 mm module; smaller motor rejected and larger model passed specified 120 ms startup screen. Four new tests and five forward regression tests passed.
- Next: actual gear/shaft/bearing geometry and ratings, mass and layout feedback, catalog provenance, multi-phase longer startup and periodic speed verification, motor electrical/thermal model, structural/external validation.

## E013 — Static shaft and support sizing
- Uniform circular shaft solver with radial point loads, balanced torques, support reactions, nominal stress/deflection and minimum basic bearing dynamic rating. Four tests passed; E012 isolated driven shaft example selects 5 mm, incompatible with original assumed 4 mm bore.
- Next: coupled gear/shaft/bearing search with complete loads, actual ratings, component geometry/mass feedback, fatigue, critical speed, FEM and external validation.

## E014 — Coupled local stage compatibility
- Enumerate common bore with gear tooth/module grid and both isolated shaft load screens. Example 36 candidates/15 accepted; selects 5 mm common diameter, maintaining compact 36/18 pair. Nominal mismatch resolved in isolated model only.
- Next: integrated physical drivetrain graph with actual geometry, shaft fits, bearings, supports and inertia/loss feedback; coupled motor/startup and structural validation.

## E015 — Drivetrain inertia feedback
- Single-stage pitch-radius annulus and shaft equivalents update the graph mass, COM, inertia and center distance; re-screen loads, shafts, motor and short startup. Two bore candidates tested, 5 mm selected. No physical layout/contact check.
- Next: actual gear geometry, complete shaft loads including linkage and startup, bearings/fit, structural and external validation.

## E016 — Independent beam FEM
- Euler-Bernoulli element stiffness, simple/cantilever constraints, point and uniform loads, refinement, energy and reaction diagnostics; closed-form comparisons and shaft deflection cross-check.
- Next: solid/shell FEM, mesh convergence, published external benchmark cases and independent external solver comparison.

## Integration strategy — active forward roadmap

E001–E016 above are historical experiments and their original follow-up notes, not a sequential backlog to repeat. Preserve their identifiers, deterministic reference implementations and evidence. E014–E016 already establish nominal gear/shaft coupling, equivalent inertia feedback and an internal beam FEM cross-check; the next increment must replace proxy assumptions with independently checked physical models, not repeat those experiments.

MechForge owns requirements, typed mechanical semantics, candidate generation, acceptance gates and evidence. Delegate established numerical, geometry and physics algorithms to interchangeable tools. Keep internal analytical solvers as cheap reference checks. Optional dependencies are not mandatory for the current deterministic core. The tools named below are candidates, not integrations already verified.

### E017 — External backend seam and first executable cross-check
- Milestone state 2026-12-13: OPEN. The exit condition (an external comparison actually run) is met with PyChrono, Pint, the skills review and the benchmark protocol; E051 and E052 transfer the planar IR into native and Chrono models. Geometry provenance across backends remains open.
- Status 2026-12-13 (see [integration status](INTEGRATION_STATUS.md)): PyChrono 10.0.0 installed in the `dynamics` profile and run as a process worker (task `chrono_dynamics`); 12 of 13 cross-checks against the native solvers pass, the held-out loaded four-bar fails work and energy (evidence/e017-chrono). Backend seam, profiles and capability probe in `mechforge/backends.py`; Pint unit audit in `mechforge/units.py` (evidence/e021-pint). BaratiLab, text-to-cad and related skills audited and pinned (evidence/e027-skills). E017 exit met for PyChrono. The held-out failure at fixed substeps stays recorded; E030 adds a substep self-convergence policy, declared before 4 new held-out cases, and all 6 cases pass unchanged tolerances (evidence/e030-chrono-convergence).
- Executed first slice: optional SciPy 1.17.0 full-coordinate acceleration formulation + DOP853, contrasted with existing reduced-coordinate RK4. Rotor, pendulum and existing geared yoke passed declared comparison thresholds; seven focused tests passed. Existing CLI retains both trajectories, exact source hashes and distinct pass/fail comparison status. See [external dynamics evidence](EXTERNAL_DYNAMICS.md).
- Remaining (updated 2026-12-13): the generic backend IR extension. The earlier list (PyChrono cross-check, reviewed skills, benchmark protocol, unit conversion, CQ Gears and CQ Warehouse) has been done since; see the status line above.
- Extend the existing versioned execution contract rather than introduce a competing harness. Define typed backend capability discovery, explicit SI boundary (evaluate Pint for input conversion), geometry units and coordinate frames, solver inputs/outputs, statuses, tolerances and provenance.
- Use a small mechanical IR extension only as required for the first two consumers: body/component identity, mass/COM/inertia, reference frames, joints, loads, operating cases, dimensions and artifact references. Do not redesign the entire core up front.
- First vertical slice: attempt PyChrono on the existing E008/E015 one-DOF mechanism, comparing the common idealized model with the reference solver for pose, speed, reaction/torque (where equivalent), and energy. Evaluate SciPy adaptive integration on E011 separately if it resolves a demonstrated numerical limitation. SymPy Mechanics/PyDy is a fallback/reference option, not a reason to install a second full runtime immediately.
- Record installability, versions, dependency/license compatibility, execution command, resource budget, stderr, raw output and reproducible comparison. Set numerical tolerances before execution; distinguish unsupported/unavailable/timeout from failed physical acceptance. If PyChrono is unavailable, retain the blocked result and continue independent work; do not simulate a successful external run.
- Start evaluating scoped Barati Lab Mechanical Engineering Skills and earthtojake/text-to-cad workflows for the development agent now. Inspect instructions, code, license and dependency footprint before adoption. Pin reviewed revisions; no wholesale prompt bundles, untrusted executable skills, credentials or paid API use. Skills are advisory, never an acceptance oracle.
- Exit: at least one external numerical comparison actually run with reproducible evidence for the overlapping model, or explicitly mark the external comparison blocked and keep E017 open. Backend absence must not break existing CLI tasks. No new CI.

### E018 — Real component geometry and coupled physical assembly
- E073 models the driven shaft's shoulder, relieved span, journals and removable spacers in the
  verified E053 layout. It checks the ring contact lands and rejects a gear trapped between two
  shoulders. Bore tolerances, retention and the full assembly motion remain open. [E073 evidence](../evidence/e073-stepped-shaft/)
- Milestone state 2026-12-13: OPEN, narrowed by E053. Load feedback done (E043). The placed
  stage STEP now exists: E053 fixes an axial layout for the E028 stage with gears, shafts and
  bearings at declared positions, records local anchors (axis origin, axis, bore) and nominal
  line-to-line fits per part, and rejects the coplanar bearing layout on measured common volume
  (evidence/e053-layout). Missing for the exit: retainers, spacers and supports are not placed
  or modelled, and catalog ratings stay withheld without sourced data.
- Status 2026-12-13 (see [integration status](INTEGRATION_STATUS.md)): CQ Gears verified against involute relations (task `gear_cad`, evidence/e018-cq-gears); cq_warehouse dimensions verified; its fused bearing STEP fails re-import, and exported as separate solids it passes (task `components`, evidence/e018-cq-warehouse, evidence/e029-bearing-step). E028 chains them into one stage assembly with BOM; the second run passes all steps (evidence/e028-transmission). E036 feeds the CAD gear masses back into the assembly screen (evidence/e036-cad-mass-feedback). E043 rebuilds the mesh force from the ideal ratio and puts all mechanism loads on both shafts: the crank shaft load rises 14.5 % (128.6 N vs 112.3 N factored), 5 mm still passes, 4 mm (stress, deflection) and 6 mm (gear rim) are rejected (evidence/e043-load-feedback). No placed stage assembly yet, so E018 stays open.
- Evaluate CQ Gears and CQ Warehouse against pinned CadQuery 2.8.0; build actual involute gears, shafts, bearings, retainers and supports with documented nominal dimensions. Prefer existing CAD backend over migration to build123d/FreeCAD. Treat generated bearing shapes separately from verified catalog ratings.
- Replace E015 annulus/shaft proxies with CAD mass properties, actual center distance, placements and joint anchors. Recompute dynamic loads, shaft sizing and motor envelopes; iterate incompatibilities instead of silently relaxing requirements.
- Introduce a minimal component record (part ID, parameter range, source/revision, material/density, fit assumptions, ratings, local ports and geometry). Evaluate PartCAD only after this vertical slice demonstrates a need for its catalog/assembly features.
- Check STEP roundtrip, units, component counts, mass/COM/inertia and static intersections. Distinguish intended gear tooth contact/fit from prohibited interference; document tolerances and absent catalog data.
- Exit: one existing stage exported as a physical assembly with coupled geometry and mass/load feedback, including explicit rejection of incompatible alternatives. No manufacture-ready claim.

### E019 — External dynamics and collision envelope
- E074 certifies nominal axial assembly of the E073 stage under the fixed gear phases and
  retains the interfering driver-first sequence as a CAD witness. Fits, retainers and
  housing access stay open. [E074 evidence](../evidence/e074-axial-install/)
- E075 couples entry clearance to the archived gear clearance bound. Its idealized bore
  window is 1.144 µm wide before other reserves. The recorded sensitivity cases consume it.
  [E075 evidence](../evidence/e075-fit-budget/)
- E076 compares the three archived gear centers with combined entry and radial margins.
  Only 13.520 mm yields a sufficient bore interval and passes the rebuilt nominal assembly check.
  Loaded gear alignment and a qualified bore specification remain open.
  [E076 evidence](../evidence/e076-gear-center-redesign/)
- Milestone state 2026-12-13: OPEN. Done in E044: the CAD-derived assembly in Chrono (three cases pass) and tooth clearance with a rejected short centre distance. E054 places the E043 linkage axially beside the stage: the coplanar default is rejected at 889.646 mm³ of measured common volume, and the stacked layout (plates 2.8 to 14 mm above the gear midplane) passes with zero common volume and a 0.6 mm certified axial lower bound on every distance (evidence/e054-linkage-layout). Missing for the exit: the clearance evidence is sampled, not a continuous guarantee, and the pin, key, guide and retainer hardware that the plates need is absent. Continuous collision with FCL stays rejected (BLOCKED upstream).
- Status 2026-12-13 (see [integration status](INTEGRATION_STATUS.md)): python-fcl distance sweep with a certified lower bound (task `collision_sweep`, evidence/e022-fcl); FCL continuous collision rejected: its answer depends on scene placement (evidence/e031-fcl-ccd). SymPy/PyDy reference equations (task `symbolic_crosscheck`, evidence/e023-sympy-pydy). MuJoCo with all-soft joints fails the gates (evidence/e026-mujoco); in minimal coordinates with one stiff loop closure it passes them (evidence/e032-mujoco-tree). Multi-phase startup and steady periodic operation from 4 phases pass declared criteria with the native solver (task `physical_screen` with `periodic`, evidence/e038-periodic-startup). E044 runs the CAD-derived 5 mm assembly in Chrono: prescribed speed (both load cases, reactions included) and forward with the motor pass the E017 rule; the certified sweep rejects a centre distance 80 µm short for tooth interference (evidence/e044-cad-dynamics). The linkage only has the compiler's CAD mass proxies with no axial placement, so its clearance is not checked.
- Expand the E017 Chrono adapter to physical assembly-derived masses, joints and time-dependent operating cases. Evaluate python-fcl for broad-phase/narrow-phase collision and distance checks; use exact CAD checks on critical configurations where practical.
- Cover startup from multiple phases, steady periodic operation, load reversals, complete shaft/linkage load paths, and explicit assumptions about losses, backlash and contact. Use adaptive time sampling or conservative bounds; sampled clearance alone is not a continuous proof.
- Add spatial/multi-DOF IR constructs when driven by an actual example. MuJoCo is an optional robotics/contact backend only when a distinct need is identified.
- Exit: comparable internal/external results on shared assumptions, explicit discrepancies, and one dynamic assembly with collision/clearance evidence and meaningful rejected cases.

### E020 — External structural verification and drivetrain ratings
- Milestone state 2026-12-13: OPEN. The exit's converged reference and assembly-derived load case are met; fatigue, bearing and gear ratings are not done (no sourced data).
- Status 2026-12-13 (see [integration status](INTEGRATION_STATUS.md)): Gmsh + CalculiX solid FEM within 0.73 % of closed form on 5 cases with refinement (task `fem_solid`, evidence/e019-gmsh-calculix). ROSS modal and critical speeds within 0.53 % on slender rotors (task `rotor_modal`, evidence/e020-ross); on the E028 L/d 6 shaft the Euler-Bernoulli gates fail, and ROSS agrees with a native Timoshenko FE reference to 1.1e-12 (evidence/e029-bearing-step). Assembly-derived load case: the E028 driven shaft under its gear mesh load, solid FEM within 0.37 % of Timoshenko; the Euler-Bernoulli screen underestimates deflection by 5.5 % (task `fem_solid`, analysis `simply_supported_point_load`, evidence/e037-shaft-fem). Fatigue and catalogue ratings not done (no sourced data).
- Evaluate Gmsh STEP meshing plus CalculiX for solid/shell structural analysis. Begin with a published beam/shaft benchmark and E016, then evaluate a real E018 part under E019 load cases. Preserve geometry-to-mesh entity mapping, load application, boundary conditions, element type, mesh refinement, reaction balance and raw solver outputs.
- Add material/source provenance, fatigue and bearing/gear rating checks only within explicitly supported assumptions; do not infer strength from CAD geometry. Evaluate ROSS on a shaft/rotor critical-speed example after supports and inertia are defined. scikit-fem may provide a lightweight independent benchmark if useful.
- E071 connects verified E070 STEP and dynamics to solid FEM for two rectangular links using balanced end tractions and distributed inertia. Both mesh comparisons pass at the nominal central section. Actual pin contact, local stresses and fatigue remain open. [E071 evidence](../evidence/e071-link-fem/)
- Exit: mesh-converged comparison on a well-posed reference with declared tolerances, then an assembly-derived load case; clearly separate nominal screens, solver verification and physical validation.

### E021 — General mechanical IR and robust multiobjective search
- Milestone state 2026-12-14: OPEN. E045 established branching and three outputs. [E046–E050](IR_SEARCH.md) exercise coupled stroke, torque and nominal pin pressure, SciPy constrained rod refinement, a between-sample rejection, corner sensitivity and exact prefiltering. [E052](../evidence/e052-mixed/) adds mixed slider and yoke branches, E061 adds four-bar rockers and [E067](../evidence/e067-mixed-rotary/) adds signed continuous rotary outputs. Robust synthesis with sourced limits and independent generalization remain open. Preserve the E039 seed 14 failure.
- Status 2026-12-13 (see [integration status](INTEGRATION_STATUS.md)): pymoo, SALib and NetworkX checked against exact small-space references (task `complementary_checks`, evidence/e024-optimization). Inside a search loop: task `stage_moo` runs pymoo NSGA-II ask/tell against the native stage evaluation on a 13 680-point grid; 4 of 5 seeds reach the declared 0.99 hypervolume ratio, seed 14 reaches 0.9876 and is kept as a failure (evidence/e039-pymoo-loop). E045 adds a typed-port IR (motor, gear stage, crank, rod, slider; rotary ports may branch) compiled to the planar graph, and task `ir_search`: on an unseen three-output requirement, 54 of 54 grid points evaluated, 2 feasible, both confirmed by closed-form kinematics and an energy-method torque (evidence/e045-ir).
- Generalize reusable typed ports, branching graphs and functional outputs without hard-coding a particular machine. Evaluate NetworkX for graph operations, SciPy for constrained continuous search and pymoo for mixed/discrete multiobjective candidates. Keep enumeration as a small-space reference.
- Add declared objectives, hard constraints, budgets, random seeds, Pareto evidence and failure reasons. Use SALib for sensitivity screening and explicit tolerance/uncertainty models where data exists; never invent probability distributions.
- E070 carries four typed output forms through the same versioned Requirements-to-Machine entry point, including native, closed-form and Chrono checks, STEP and sampled load transfer. [E070 evidence](../evidence/e070-typed-machine/)
- Exit: independently verify every returned candidate; compare against exhaustive small-space results and an unseen requirement variant. Report coverage and cost, not global optimality unless proven.

### E022 — Inverse mechanism synthesis and architecture discovery
- Milestone state 2026-12-14: OPEN. E060 generates series stage chains with prefix sharing and checks each architecture through the typed IR. The development case verifies two two-stage architectures. E061 and E067 exercise rocker and rotary productions. Independent generalization and additional families remain open.
- Status 2026-12-14 (see [integration status](INTEGRATION_STATUS.md)): LInK REJECTED (CC BY-NC-SA, CUDA, downloaded checkpoints). LinkD kinematics match native; trained model not public (evidence/e027-skills). E060 (`mechforge/synthesis.py`): grammar productions P1-P6, 49 type-valid architectures on the development case, canonical dedup over components and connections, 2 verified winners outside the baseline's enumerable space.
- Evaluate MIT LInK and Barati Lab LinkD/linkage-synthesis as optional proposal generators for requested trajectories. Verify project identity, license, weights/dataset availability, runtime and supported mechanism domain before running. No mandatory GPU or paid API.
- Keep proposal generation separate from deterministic evaluation: topology validity, mobility, path error, branch continuity, load cases, collision, manufacturability limits and independent verification.
- Compare with existing grammar/search baselines on predeclared held-out curves and infeasible cases. Reject visually plausible mechanisms that fail constraints.
- Exit: demonstrated incremental coverage or quality on held-out requirements; otherwise keep experimental or reject integration.

### E023 — Multiphysics and control
- Milestone state 2026-12-14: OPEN. E062's 111:1 drive is rejected on gearhead input speed. E063's 62:1 drive passes the nominal static case and rejects twice the demand. E065 uses a common torque-speed characteristic with independent drivetrain limits and compares coupled RK4, Radau and BDF on a separate, explicitly declared 35:1 scenario. Radau and BDF pass the short transient gates with reflected rotor inertia. Controller ratings, braking, overload duration, continuous-duty validation and physical measurements remain open. [E065 evidence](../evidence/e065-drive-integrators/)
- Status 2026-12-14 (see [integration status](INTEGRATION_STATUS.md)): python-control PI loop checked against analytic poles (evidence/e024-optimization). OpenModelica 1.27.2 reproduces the rotor closed form and the native pendulum (evidence/e033-openmodelica). Its FMI 2.0 FMUs of both models run in FMPy and pass the same tolerances in model exchange; co-simulation with the default solver does not and is reported only (evidence/e041-fmu).
- Evaluate OpenModelica/OMPython and FMPy/FMI for electromechanical co-simulation; Python Control for controller/stability analysis. Model motor electrical/thermal limits and operating duty with sourced inputs. Define coupling, time step, units, stability and energy balance.
- Add hydraulics, pneumatics, fluids or electronics only on evidence-driven demand; OpenFOAM/KiCad are domain-specific candidates, not core requirements.
- Exit: one coupled system with independent reference and explicit limits; not merely successful file export.

### E024 — Agent execution and reusable engineering knowledge
- Milestone state 2026-12-14: OPEN. E040's scripted client and E068's interactive Codex session run with a local allowlist, deterministic checks and budget stops. Matched evaluations of agent contribution and independent held-out tasks remain open. [E068 evidence](../evidence/e068-codex/)
- Connect the E004 CLI through an optional local Codex or MCP adapter with bounded revision budgets, allowlisted tools, isolated working directories, raw input/output/stderr and stop conditions. Use existing subscription/local execution only where supported; no API keys, added billing or credential extraction. Agent-assisted development and solver integration are separate from automated agent execution.
- Evaluate selected reviewed skills from Barati Lab, text-to-cad and related CAD Agent workflows on the same held-out tasks against an unassisted baseline. Adopt only if they improve verified outcome or cost. Record provenance and assumptions; never relax hard constraints or permit arbitrary downloaded scripts as a side effect of reading a skill.
- Exit: a reproducible requirements-to-candidate loop with an independently checked result and a recorded failure/stop case. If subscription execution is unavailable, document the blocker rather than fabricate evidence.

### E025 — Engineering deliverables and visualization
- Milestone state 2026-12-14: OPEN. E028 writes a BOM and report and E042 draws both gears. E058 introduced fit callouts from ISO 286-1/-2. E073 adds segmented shaft STEP geometry, removable spacer solids, a remeasured DXF and a nominal insertion sequence for the isolated driven side. Full assembly instructions, actual bore tolerances, retention, material grade and heat treatment remain open. [E073 evidence](../evidence/e073-stepped-shaft/)
- Status 2026-12-13 (see [integration status](INTEGRATION_STATUS.md)): E028 writes a BOM and report from run evidence. build123d run only as a second STEP reader (evidence/e025-build123d). DXF profiles and dimensioned DXF drawings of both E028 gears, measured back with ezdxf (evidence/e042-drawings); tolerances, fits and material left NOT SPECIFIED. E058 draws the placed driven shaft from the accepted E053 layout with the same ezdxf readback (evidence/e058-shaft-drawing). FreeCAD reads the E028 STEP files like CadQuery (evidence/e034-freecad); Blender's bpy measures and renders the gears headless (evidence/e035-blender); PartCAD not installed ([execution profiles](EXECUTION_PROFILES.md)).
- Add sourced BOM, drawings, fits/tolerances, assembly instructions and DXF where suitable. Evaluate FreeCAD for editable review and drawings, PartCAD for versioned component exchange, build123d only for a demonstrated CAD capability gap.
- Blender/Blender Skills can be used earlier for development inspection, but the product integration belongs here: headless rendering, exploded views and animation driven by verified STEP-derived geometry and solver trajectories, not invented physics. Validate transforms, scale and frame correspondence.
- Exit: reproducible machine package with traceable dimensions and clearly identified assumptions/unverified items. No automatic fabrication or safety certification.

### E026+ — Independent validation and generalization
- Milestone state 2026-12-14: OPEN. Protocol v1 remains frozen. The protocol runner records one attempt per registered case, artifact hashes and coverage scores. Source selection and evaluations await the owner or an independent evaluator. [Benchmark intake](../benchmarks/SELECTION_REQUEST.md)
- E079 records sampled resident memory across the runner and solver processes.
  The Windows instrumentation probe passed. Independent benchmark selection
  remains external. [E079 evidence](../evidence/e079-benchmark-memory/)
- Define a frozen benchmark protocol early (during E017), then select five independently authored, sufficiently complete mechanical system requirements across distinct architectures (e.g. reducer, reciprocating machine, manipulator, pump, handling/classification machine). Examples are candidate domains, not selected benchmark sources. Record source/license, scope, missing data, acceptance criteria and test splits before implementation. Do not silently fill missing requirements or adapt the engine uniquely to each case.
- Evaluate verified task coverage, hard-constraint violations, unsupported cases, candidate quality, runtime/resource cost, reproducibility, and independent solver/physical evidence. Keep development cases separate from held-out cases; report failures.
- Exit criteria are scoped to supported domains. Physical testing and qualified engineering review remain necessary before manufacture/use.

### Execution policy and dependency decisions
- Parallelizable: E017 backend feasibility and reviewed skill audit; E018 geometry and E020 simple external structural benchmark; benchmark source collection from E017 onward. Full assembly dynamics precede assembly-derived structural acceptance. Agent skills can inform development throughout; E024 concerns automated agent execution. Do not block all progress on one unavailable dependency.
- Status per tool: proposed / feasibility checked / integrated / externally cross-checked / rejected or blocked. Each adapter must earn adoption through executable evidence; a dependency import, sample render, or literature claim is insufficient.
- Keep heavyweight tools behind optional profiles/process adapters, version pins and resource/time limits. Preserve existing run artifacts, source hashes, complete rejection logs and limitations. Use local targeted tests and relevant regression batches; no new CI or paid services without explicit approval.
- Licensing: project license remains undecided; review each candidate's license and redistribution constraints before vendoring or distributing. Do not assume all optional libraries have compatible terms.
- References for evaluation (not compatibility claims): [Chrono](https://projectchrono.org/), [CadQuery](https://github.com/CadQuery/cadquery), [CQ Gears](https://github.com/meadiode/cq_gears), [CQ Warehouse](https://github.com/gumyr/cq_warehouse), [Gmsh](https://gmsh.info/), [CalculiX](https://www.calculix.de/), [ROSS](https://ross.readthedocs.io/), [pymoo](https://pymoo.org/), [LInK](https://github.com/ahnobari/LInK), [Barati Lab skills](https://github.com/BaratiLab/mechanical-engineering-skills), [text-to-cad](https://github.com/earthtojake/text-to-cad), [OpenModelica](https://openmodelica.org/), [PartCAD](https://github.com/partcad/partcad), [Blender Skills](https://github.com/el4cteo/blender-skills).

## Non-goals
- Universal mechanical engineering automation claims without evidence.
- Unvalidated safety-critical designs or autonomous fabrication.
