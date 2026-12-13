# E019 Gmsh + CalculiX evidence

Pipeline: CadQuery 2.8.0 writes the STEP solid (`cad` profile, `workers/cad_prismatic.py`) ->
Gmsh 4.15.2 imports it (mm scaled to m) and meshes quadratic tetrahedra -> consistent nodal
surface loads -> CalculiX 2.24 linear static (`structural` profile, `workers/fem_solid.py`).
Command: `python -m mechforge.fem_examples run OUT`. Material constants are assumed
(E = 210 GPa, nu = 0.3); tolerances were fixed in `mechforge/fem_examples.py` before the first run.

Final run (`run/`): `checks_passed`, 5 cases x 3 meshes (3, 4 and 6 elements across the section).

| Case | Quantity | FEM (finest) | Closed form | Error | Change on last refinement |
|---|---|---|---|---|---|
| bar 10x10x100 mm cantilever, 100 N | tip deflection | -0.19054 mm | -0.19193 mm (Timoshenko, Cowper) | 0.73 % | 0.055 % |
| | mid-span bending stress | 30.004 MPa | 30.000 MPa | 0.014 % | 0.019 % |
| bar simply supported, 1000 N uniform | mid-span deflection | -0.075988 mm | -0.076226 mm | 0.31 % | 0.022 % |
| | mid-span bending stress | -75.047 MPa | -75.000 MPa | 0.062 % | 0.004 % |
| shaft d10 x 100 mm cantilever, 100 N | tip deflection | -0.32298 mm | -0.32514 mm | 0.66 % | 0.053 % |
| | mid-span bending stress | 50.974 MPa | 50.930 MPa | 0.087 % | 0.17 % |
| shaft torsion 10 N*m | tip twist | 0.012611 rad | 0.012611 rad | 0.0013 % | 0.003 % |
| | surface shear | 50.979 MPa | 50.930 MPa | 0.096 % | 0.13 % |
| shaft bending + torsion | top-fibre von Mises | 101.93 MPa | 101.86 MPa | 0.069 % | 0.17 % |

Equilibrium (CalculiX reaction totals vs applied load) holds to 8e-9 relative. The clamped 3D
faces are slightly stiffer than the beam models, which is why the cantilever deflections sit 0.6-0.7 %
below Timoshenko while converging. The native Euler-Bernoulli beam FEM gives 0.19048 mm and
0.074405 mm for the two bar cases (no shear term), reported only.

First run (`first-run-failures.json`) failed 6 checks, kept as found:
- equilibrium read from the `.frd` file, which stores reactions with 5 significant digits (about 2e-6
  relative error, above the 1e-6 limit); reactions are now read from CalculiX's `*NODE PRINT TOTALS`;
- the simply supported case put 4.58 N of the 1000 N on nodes whose vertical displacement is
  constrained; those loads go straight to the support and are now accounted for in the balance;
- the combined case's twist was off by 20 % because the end-face motion was averaged over
  unevenly placed nodes, so bending translation leaked into the twist; the reduction now fits an
  in-plane rigid motion (translation plus rotation) by least squares.
No tolerance was changed between the runs.

Raw files: STEP, mesh, CalculiX input and result files are kept for the coarsest mesh of each case;
for the 4- and 6-division meshes, `job.frd`, `job.inp` and `mesh.msh` (about 60 MB) are not in git.
Their SHA-256 hashes are in `run/manifest.json`, so `python -m mechforge.run verify run` lists them as
missing and nothing as modified; rerunning the command regenerates them.

Limitations: linear elastic, prismatic parts, stresses compared away from supports and loads only;
no fillets, keyways, contact, fatigue, plasticity or buckling.
