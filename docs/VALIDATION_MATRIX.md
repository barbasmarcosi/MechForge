# Validation matrix

Baseline `bcd2f58` on 2026-12-13. This is an index of previously recorded runs. It makes no claim of a new local execution. A linked experiment folder contains its procedure, declarations, results and caveats. The version key is the profile in [Execution profiles](EXECUTION_PROFILES.md), refined by each run manifest. The [capability matrix](CAPABILITY_MATRIX.md) distinguishes adoption from agreement. The [traceability register](ROADMAP_TRACEABILITY.md) maps these IDs to acceptance decisions.

Implementation and test stems refer to `mechforge/<stem>.py` and `tests/test_<stem>.py`. A probe uses the named script in the evidence directory. A matching test exercises the contract and may cover fewer cases than the experiment. A skip supplies no evidence. Unless stated, values below are observations, never new tolerances.

| ID and evidence | Implementation / test or probe | Profile | Comparison and result | Scope or counterexample |
|---|---|---|---|---|
| [V17S](EXTERNAL_DYNAMICS.md) | external / external | core | DOP853 vs reduced RK4, three cases pass | shared kinematics and Jacobian |
| [V17](../evidence/e017-chrono/) | chrono_dynamics, workers/chrono_planar / chrono | dynamics | 12/13 pass against native planar or forward solvers | fixed 100 substeps misses work and energy on loaded four-bar |
| [V18G](../evidence/e018-cq-gears/) | gear_cad / gear_cad | cad | 18/36, module 0.5 mm, tooth thickness within 2.6 µm of involute reference | zero-backlash overlap at nominal spacing |
| [V18B](../evidence/e018-cq-warehouse/) | components / components | cad | 625, M5 screw and nut dimensions within 0.0001 mm of tables | fused bearing STEP invalid, 7.7% volume excess |
| [V19](../evidence/e019-gmsh-calculix/) | fem_solid / fem_solid | cad, structural | five cases, three meshes each, maximum 0.73% error vs beam/bar theory | six initial failures retained, large raw artifacts omitted |
| [V20](../evidence/e020-ross/) | rotor_modal / rotor_modal | structural | L/d 30 shaft and Jeffcott rotor within 0.53% of analytical/native references | support idealization |
| [V21](../evidence/e021-pint/) | units / units | Pint | key grammar and unit boundaries audited, test injections detected | internal units not proved |
| [V22](../evidence/e022-fcl/) | collision / collision | cad | 88 method checks pass, distance bounds between samples | only modeled trajectories and pairs |
| [V23](../evidence/e023-sympy-pydy/) | symbolic / symbolic | SymPy, PyDy | 43 native comparisons pass | Kane start NaN, Lagrange multipliers used on slider-crank |
| [V24](../evidence/e024-optimization/) | complementary / complementary | optimization | hypervolume ratio 0.992–0.999 vs exact front, Sobol errors ≤0.00041, five mobility matches, shaft and PI references pass | assumed uniform ranges, one shaft variable, linear control |
| [V25](../evidence/e025-build123d/) | step_interop.py | cad2 | 6/7 STEP matches within 3.2e-13 | fused bearing exception, shared kernel family |
| [V26](../evidence/e026-mujoco/) | compare.py | mujoco | all-soft constraint formulation fails | retain failure separately from V32 |
| [V27](../evidence/e027-skills/) | linkage_crosscheck.py, me_sizing_crosscheck.py | reference review | linkage error ≤1.8e-16 m, bearing relation matches, stress within printed precision | common formulas, no trained synthesis |
| [V28](../evidence/e028-transmission/) | transmission / transmission | cad, structural | run2 passes six steps, report and BOM emitted | first bearing and rotor failures retained, CCD disabled |
| [V29](../evidence/e029-bearing-step/) | components, rotor_modal / components, rotor_modal | cad, structural, cad2 | 14 solids re-import valid within 1.4e-12, short shaft Timoshenko modal agreement 1.1e-12 at rest | Euler–Bernoulli differences 2.96% and 8.07% in V28 |
| [V30](../evidence/e030-chrono-convergence/) | chrono_dynamics / chrono | dynamics | six pass, four new held-out cases, unchanged gates | error estimator understated one error by factor 12 |
| [V31](../evidence/e031-fcl-ccd/) | probe.py, probe2.py, probe3.py | cad | translation changes false contact count, 4/5 placements miss real contact | CCD rejected |
| [V32](../evidence/e032-mujoco-tree/) | compare.py | mujoco | tree and stiff closure pass vs native, closure 9.7e-10 m | near 1e-9 m gate, revolute only |
| [V33](../evidence/e033-openmodelica/) | run.mos, compare.py | mf-modelica | rotor within 6.0e-11 rad/s of analytical, pendulum within 2.0e-10 J of native | hand-authored equations |
| [V34](../evidence/e034-freecad/) | reread.py, compare.py | mf-freecad, cad | count, validity and volume agree on gears and bearing | common OpenCASCADE lineage |
| [V35](../evidence/e035-blender/) | export_stl.py, blender_check.py | cad, blender | closed gear meshes, volume within 3.3e-5 of B-rep, CPU render | static inspection |
| [V36](../evidence/e036-cad-mass-feedback/) | assembly / assembly, run_e036.py | cad | annulus vs CAD masses differ by 1.3% and 3.5%, decision unchanged | sensitivity comparison |
| [V37](../evidence/e037-shaft-fem/) | fem_solid / fem_solid, run_e037.py | cad, structural | driven shaft vs Timoshenko, 0.23% deflection and 0.37% stress differences | Euler–Bernoulli underpredicts deflection 5.5%, plane tolerance crash preserved |
| [V38](../evidence/e038-periodic-startup/) | physical / physical, run_e038.py | cad | four starting phases pass native periodic criteria | prescribed model, no hardware test |
| [V39](../evidence/e039-pymoo-loop/) | moo / moo | optimization | 13,680 designs, 4/5 seeds reach 0.99 of exact hypervolume | seed 14 fails at 0.9876 |
| [V40](../evidence/e040-agent-adapter/) | agent_mcp, agent_loop / agent_mcp | core | 5 mm stage, beam difference 8e-12, 10× overload stops on budget | scripted client |
| [V41](../evidence/e041-fmu/) | export.mos, simulate_fmu.py, compare.py | mf-modelica, fmi | FMI 2 model exchange passes V33 gates, pendulum angle within 1.7e-10 rad | default co-simulation difference up to 5.7e-3 rad, diagnostic only |
| [V42](../evidence/e042-drawings/) | drawings / drawings | cad | two gear profile areas within 2.4e-5 of CAD, dimension readback | first text 100× too large despite previous checks |
| [V43](../evidence/e043-load-feedback/) | load_feedback / load_feedback | cad | factored crank-shaft force 128.6 vs 112.3 N, 5 mm passes, 4 and 6 mm rejected | mid-span force assumption |
| [V44](../evidence/e044-cad-dynamics/) | chrono_dynamics, collision / chrono, collision | dynamics, cad | two prescribed cases and one forward case pass, 80 µm short spacing rejected | gear envelope only, disabled CCD checks skipped |
| [V45](../evidence/e045-ir/) | ir, ir_examples / ir | core | 54/54 solved, 2 feasible, both verified against closed form and energy torque, worst pose error 6.8e-13 and torque error 5.1e-11 N·m | stroke explains all rejections, 56.2 s search and 2.9 s verification in archived report |
| [V46](../evidence/e046-pin/) | ir / ir | core | one of eight passes at both resolutions, every gate active | synthetic pressure limit |
| [V47](../evidence/e047-refine/) | ir_refine / ir_refine | SciPy 1.17 | lighter boundary design, infeasible case stopped | rejected by V48 |
| [V48](../evidence/e048-pressure/) | ir_refine / ir_refine | SciPy 1.17 | dense peak check and corrected refinement | negligible margin |
| [V49](../evidence/e049-corners/) | run.py / ir | core + SciPy | only the 80 mm rod passed all eight corners | assumed finite perturbations |
| [V50](../evidence/e050-prefilter/) | ir / ir | core | two dynamic solves and 52 exact rejections, same V45 decision | no skipped loads |
| [V51](../evidence/e051-ir-chrono/) | ir_chrono, chrono_dynamics / ir_chrono, chrono | PyChrono 10.0.0 | V46 and V48 archived nominal winners passed nine comparisons each | shared analytical masses and joints |
| [V52](../evidence/e052-mixed/) | ir, ir_chrono / ir, ir_chrono | core, PyChrono | one verified mixed design of four, two slot geometry rejections, 240 reaction comparisons per branch | point-on-line constraint, no contact dynamics |
| [V53](../evidence/e053-layout/) | axial_stage / axial_stage | cad | staggered bearing layout passes 28 pairwise checks and 60/60 STEP solids; coplanar layout rejected at 62.25 mm³ per pair | one static pose, nominal fits, no retainers or housing |
| [V54](../evidence/e054-linkage-layout/) | linkage_layout / linkage_layout | cad | coplanar linkage rejected at 889.646 mm³; stacked layout passes with 0 common volume and a cycle-continuous 0.6 mm axial bound | no pin or guide hardware |
| [V55](../evidence/e055-electromech/) | electromech / electromech | core | sourced Pololu #4742 nameplate: stage demand passes at 14.75 % stall current; doubled load rejected at 25.86 %; line maximum 11.861 W vs stated 12 W | static screening, no thermal or controller dynamics |
| [V56](../evidence/e056-electrodrive/) | electromech / electromech | core, cad | coupled startup of the E043 mechanism: speed ripple 9.6 % fails the 5 % band (kept), steady current 23.7 % passes, quasi-static agreement 9.6 % inside 10 % | rotor inertia and gain assumed, window not whole revolutions |
| [V57](../evidence/e057-electrodrive-rev/) | electromech / electromech | core, cad | whole-revolution steady current 25.80 % exceeds the 25 % guideline (kept); quasi-static agreement 0.19 %; speed band still fails at 9.6 % | one settled revolution, inertia and gain assumed |
| [V58](../evidence/e058-shaft-drawing/) | shaft_drawing / shaft_drawing | cad | placed shaft drawn to scale with six seat faces and the 39/30/5/5/18/2 mm chain, ezdxf readback passes all declared checks, seat fits sourced from ISO 286 (Ø5 k6 / Ø5 h6) | stepped seat geometry not modelled, material unsourced |
| [V59](../evidence/e059-electrodrive-controller/) | electromech / electromech | core, cad | stiff controller meets the speed band (90.99 rpm) but saturates at stall and fails the energy gate; current-limited drive settles at 38 rpm against 90 - the guideline failure is structural | inertia and gains assumed, no thermal model |
| [V60](../evidence/e060-synthesis/) | synthesis / synthesis | core | typed-graph grammar: 49 type-valid architectures, 2 verified two-stage designs (chains [-2,-3] and [-3,-2]) where the E045/E052 baseline space is empty | development case, slider converters only, no pin gates |
| [V61](../evidence/e061-synthesis-rocker/) | synthesis / synthesis | core | four-bar rocker family in the IR and grammar: solver vs closed form at pose 7.5e-13 and torque 1.3e-11 N·m, stroke 0.5895 rad | development case, one pivot option, branch declared |
| [V62](../evidence/e062-electromech-maxon/) | electromech / electromech | core, cad | 111:1 pairing rejected on gearhead input speed, 11,700 rpm at no load against 10,000 rpm allowed | original success claim superseded by the preserved rejection |
| [V63](../evidence/e063-electromech-redimensioned/) | electromech | core, cad | 62:1 pairing passes nominal static demand and rejects double demand | recorded transient fails the speed and refinement gates |
| [V65](../evidence/e065-drive-integrators/) | coupled electromechanical startup | core, cad | Radau and BDF agree with reflected rotor inertia. RK4 fails at the declared grid. The zero-rotor variant changes the transmitted torque substantially. | assumed efficiency, short run, braking and controller ratings pending |
| [V66](../evidence/e066-machine/) | requirements_to_machine | core, cad, dynamics | finite planar search, two Chrono passes, STEP round trips, BOM and verified manifest | CAD mass proxies, sampled checks and ideal joints |
| [V67](../evidence/e067-mixed-rotary/) | typed synthesis | core | signed rotary output and simultaneous linear constraint verified against closed form | ideal ratios and prescribed speed |
| [V68](../evidence/e068-codex/) | interactive Codex via local MCP | core | initial bore rejected, bounded redesign, separate beam FEM, all manifests verified, budget stop | single development case with a shared idealized beam model |
| [V69](../evidence/e069-independent-redesign/) | bounded independent candidate search | core, cad, dynamics | Chrono evaluates two converters against the same tighter bound and rejects both on loaded acceleration error | negative development test, with successful alternate packaging covered by a focused test |
| [V70](../evidence/e070-typed-machine/) | typed machine and structural load transfer | core, cad, dynamics | four simultaneous output forms, STEP checks against the dynamics mass model, Chrono force comparisons and sampled per-body force and moment closure | ideal loads and joints, without physical supports or strength validation |
| [V71](../evidence/e071-link-fem/) | `link_fem` on two E070 rods | core, cad, structural | archived STEP and sampled dynamics to C3D10 solid FEM, below 0.014% normalized midsection stress error and 0.017% mesh change | ideal centered pin forces, rectangular proxy and sampled nominal stress |
| [V72](../evidence/e072-structural-machine/) | machine with required `link_fem` | core, cad, dynamics, structural | demand, synthesis, STEP, Chrono, sampled loads and solid FEM are verified in one run | same idealized rod and midsection comparison scope as V71 |

## Reading the evidence

For a complete run directory, use `python -m mechforge.run verify DIR`. This checks byte integrity against the local manifest. Inspect missing files and line-ending transformations before relying on any failure or treating an archive as reproducible. Regenerate in a fresh directory with the matching profile and original request. Keep raw stderr for exceptions. Compare physical outputs under the original gates, recording any hash differences separately. Probe folders need their own README procedure. A manifest pass alone gives no numerical or physical assurance.

The older [experiment notes](EXPERIMENTS.md), [README](../README.md) and strategic history in [ROADMAP](ROADMAP.md) are the historical references for H01–H16. They have less complete provenance than the worker runs. None of these sources supplies physical measurements or professional certification.
