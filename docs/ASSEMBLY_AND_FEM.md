# E015/E016 — Drivetrain feedback and beam finite elements

E015 couples a single external-ratio stage to the existing planar graph. Replace the upstream proxy rotor with a pitch-radius annular gear and solid shaft, add downstream gear/shaft masses to the crank, relocate the upstream pivot to the calculated center distance, recalculate COM and inertia by the parallel-axis theorem and transform all affected local joint anchors. Recalculate kinematics, ideal stage torque, shaft checks, motor envelope and startup. Candidate grids limited to 12; candidates not run through startup are explicitly marked. No actual tooth geometry, bearings, pin mass, housing, mesh loss, contact or all linkage loads on shafts.

E016 is an independent linear Euler-Bernoulli beam element implementation with consistent uniform load vector, arbitrary point load stations, simple and cantilever boundary conditions, nodal displacement/rotation, reactions, energy diagnostic and mesh refinement. Closed-form reference: https://eng.libretexts.org/Bookshelves/Mechanical_Engineering/Mechanics_of_Materials_%28Roylance%29/04%253A_Bending/4.03%253A_Beam_Displacements . This is not an external FEM solver or 3D structural analysis. It shares the assumptions of the shaft analytical beam model.

## Reproduce
```sh
python -c "import json; from mechforge.assembly_examples import request; print(json.dumps(dict(schema_version=1,task='assembly_screen',spec=request())))" > request.json
python -m mechforge.run execute request.json --out build/assembly-001
python -m mechforge.run verify build/assembly-001
```
For beam_fem: spec has length_m, young_pa, second_moment_m4, elements (1..50 initial), support ('simple'/'cantilever'), point_loads (list of x_m/force_n), optional uniform_load_n_m. Status beam_solved means a linear FEM solution, not accepted design.

## Local evidence
Two candidates in E015: 36/18 teeth, module 0.5 mm, common nominal bore 4 or 5 mm; 4 mm failed driver and driven stress/deflection, 5 mm passed. Equivalent moving mass 0.0318789851191831 kg, worst sampled torque 0.6333612626923021 N*m; load case 90 rpm/15 N, peak linear speed 0.39755360011417606 m/s; startup refined 0.12 s, 73.52916491354935 rpm, 0.14880087627500993 rev, max energy residual 2.6701540885187836e-05 J, refinement rpm difference 0.000642193088140175. The annuli use assumed density 7850 kg/m³, width 4 mm, shaft length 30 mm; no gear geometry certification. The driver/driven nominal stress remains 95.960107/76.401004 MPa; FEM vs closed form deflection difference 3.9471735342050396e-19 m on both shafts. At constant speed added coaxial inertia does not require acceleration torque; the resulting peak torque remains unchanged. Startup does include the added inertia. FEM beam demonstration 0.3 m, E=200 GPa, I=1e-8 m4, central 100 N: FEM deflection 2.8125000000000287e-05 m.

Three beam tests and three assembly tests passed locally before final changes to budget and status reporting; final beam_fem and assembly_screen runs both completed and integrity verified. Combined execution hit the outer timeout after both runs, before the trailing test rerun. No full historical regression: Git clone blocked by DNS. No CI or paid services. External reference is an analytical formula, not an externally authored complete mechanical system benchmark.

## External structural tools (2026-12-13)
Solid FEM with Gmsh + CalculiX (task `fem_solid`, evidence/e019-gmsh-calculix) and rotor modal analysis with ROSS (task `rotor_modal`, evidence/e020-ross) now check these beam results from outside. See [integration status](INTEGRATION_STATUS.md).

## CAD gear properties (E036)

`assembly_screen` accepts an optional `gear_properties` list, one entry per gear with `teeth`,
`bore_m`, `module_m`, `width_m`, `density_kg_m3`, `mass_kg`, `polar_inertia_kg_m2` and `source`. Each
gear must match exactly one entry, or the candidate fails; the annulus estimate is not used as a
fallback. Each candidate's `properties` records `gear_source`. With the E028 CQ Gears values the
gear masses drop 1.3 % and 3.5 % and the result is unchanged (evidence/e036-cad-mass-feedback).
