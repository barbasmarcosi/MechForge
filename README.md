# MechForge

Requirements-to-Machine: experimental deterministic mechanical synthesis and verification under an AI engineering agent. Not a production engineering or safety certification system.

## Run

The [Requirements-to-Machine v1 task](docs/REQUIREMENTS_TO_MACHINE.md) takes a declarative planar
reciprocation request through bounded synthesis, CAD-derived mass, independent Chrono comparisons
and a hashed STEP, BOM and report package. See [the development request](examples/requirements-to-machine.json).
Python 3.10+ for the deterministic core:
```sh
python -m unittest discover -s tests -v
python -m mechforge examples/fourbar.json --output result.json
```
Optional CAD backend:
```sh
python -m pip install -r requirements-cad.txt
python -m mechforge.cad result.json build/cad --theta 90
```
E001 searches 180 four-bar candidates; E002 generates four parametric link plates, individual STEP files and a static compound STEP, then checks imported geometry against analytical dimensions. See docs/ROADMAP.md and docs/EXPERIMENTS.md.
No CI or paid services configured. License pending owner choice.

Cross-check the sampled synthesis with a closed-form geometric solution:
```sh
python -m mechforge.verify examples/fourbar.json
```

## E003 — Prescribed-speed inverse dynamics (optional NumPy)
```sh
python -m pip install -r requirements-dynamics.txt
python -m mechforge.dynamics examples/dynamics.json --output dynamics-result.json
```
The result contains every sampled position, input torque, joint reaction magnitudes, power balance and summary. This is an idealized rigid-body model, not a motor selection or structural safety certificate.

## E007 — Integrated design search
```sh
python -m pip install -r requirements-cad.txt -r requirements-dynamics.txt
mkdir -p build
python -m mechforge.pipeline examples/pipeline.json --output build/pipeline.json --cad build/cad
```
The full result includes all candidate rejection reasons, CAD-derived plate mass/inertia, sampled dynamic loads, conservative ideal pin-to-plate/pin clearance and nominal stress screens. The selected candidate is refined at twice the angular resolution and exported as an eight-solid STEP with static overlap and roundtrip checks. A null winner means no accepted candidate, not proof of impossibility. See examples/pipeline-summary.json. No manufacturing or safety certification.

## E006 — First architecture selection
```sh
python -m mechforge.architectures examples/reciprocation.json --output build/reciprocation.json
python -m mechforge.architectures examples/reciprocation-asymmetric.json --output build/reciprocation-asymmetric.json
```
Compares ideal Scotch yoke and centered slider-crank mechanisms for the same linear stroke, speed, force and endpoint acceleration constraints. Different requirements select different architectures. Quasi-static virtual work only: not comparable to full inverse dynamics of E003.

## E004 — Versioned local agent interface
See [agent execution contract](docs/AGENT_INTERFACE.md). Run both supported tasks through `python -m mechforge.run execute request.json --out build/run-001`; verify generated artifacts with `python -m mechforge.run verify build/run-001`. Provider-independent deterministic interface; no LLM invocation yet.

## E008 — Composable planar mechanism graph
See [planar graph contract](docs/PLANAR_GRAPH.md). Generic position, velocity, acceleration and inverse dynamics solver for supplied one-DOF rigid-body graphs. Four mechanism examples including an ideal angular transmission coupled to a Scotch yoke. Local example evidence in examples/planar-summary.json.

## E009 — Multi-case parametric graph synthesis
See [graph search contract](docs/GRAPH_SEARCH.md). Select among supplied graph templates using common functional constraints across multiple operating cases, with candidate rejection reasons and refined verification.

## E010 — Component-chain compiler
See [compiler contract and experiments](docs/COMPILER.md). Generates graph candidates from a bounded composition grammar and derives mass/inertia from CAD proxy geometry. The new `compiled_chain` run task emits verified STEP proxy parts and an illustrative compound.

## E011 — Torque-driven forward dynamics
See [forward dynamics and experiment](docs/FORWARD.md). Simulate a supplied planar graph with a constant applied motor torque and damping, rather than assuming constant RPM. New `forward_graph` run task retains complete trajectory and energy-balance evidence.

## E012 — Preliminary transmission and actuator gate
See [physical screening contract](docs/PHYSICAL_SCREEN.md). `physical_screen` combines the compiler with ideal spur gear geometry, explicit mesh-force screening, motor envelope, and a short torque-driven startup/refinement gate. Not a manufacturing or component certification.

## E013 — Static shaft and support sizing
See [shaft screen](docs/SHAFT_SCREEN.md). `shaft_screen` checks explicit static loads against nominal stress/deflection limits, computes minimum basic ball-bearing rating, and detects an illustrative gear bore mismatch. Independent load case, not assembled drivetrain verification.

## E014 — Local gear/shaft compatibility search
`stage_screen` couples gear geometry and isolated shaft screening through a common nominal bore. See [stage screen](docs/STAGE_SCREEN.md). No full assembly verification.

## E015/E016 — Coupled drivetrain feedback and beam FEM
See [assembly and FEM](docs/ASSEMBLY_AND_FEM.md). Two new tasks, `assembly_screen` and `beam_fem`, update equivalent drivetrain masses and inertia, recalculate ideal loads and compare shaft deflection with independent beam FEM. Not a complete assembly validation.

## E017 — External numerical dynamics cross-check (partial)
See [external dynamics](docs/EXTERNAL_DYNAMICS.md). Optional SciPy DOP853 full-coordinate integration compares trajectories against the native reduced-coordinate RK4 solver. `external_dynamics` retains both trajectories and explicit comparison tolerances. Three local cases passed; PyChrono is still unavailable. Numerical agreement is not physical validation.

## External tools (2026-12-13)
Each external tool runs in its own interpreter as a process worker; see [execution profiles](docs/EXECUTION_PROFILES.md) for exact versions and installs, and [integration status](docs/INTEGRATION_STATUS.md) for what each tool was checked against and what failed. New run tasks: `chrono_dynamics` (PyChrono), `gear_cad` (CQ Gears), `components` (cq_warehouse), `fem_solid` (Gmsh + CalculiX), `rotor_modal` (ROSS), `collision_sweep` (python-fcl), `symbolic_crosscheck` (SymPy/PyDy), `complementary_checks` (pymoo, SALib, OpenMDAO, NetworkX, python-control). `python -m mechforge.units RUN_DIR...` audits units with Pint. Evidence for each is under `evidence/`.
`chrono_dynamics` takes an optional `substep_policy` (E030) and `assembly_screen` an optional `gear_properties` list of CAD masses (E036).
Probes outside the task list: MuJoCo in minimal coordinates (E032), OpenModelica (E033), FreeCAD (E034) and Blender's bpy (E035).

## E028 — Requirements to STEP, BOM and report
```sh
python -m mechforge.transmission evidence/my-run   # output folder must be inside the repository
```
Chains stage_screen, gear_cad, components, rotor_modal and collision_sweep runs plus the Pint audit for one spur reduction stage, then writes `bom.json` and `report.md` from those runs only. Failed checks are listed in the report. Preliminary screen; not fit for manufacture.
