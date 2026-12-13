# E021: Pint unit checks at system boundaries

Status: EXECUTED. All 19 committed run folders (E017 to E020) pass; 115 boundary checks and
59,572 unit-suffixed keys were checked.

Tool: Pint 0.26.2 (BSD-3-Clause), installed in the `core` and `cad` profiles from PyPI.
Code: `mechforge/units.py`; tests: `tests/test_units.py`.

Command, from the repository root:

    /home/claude/venvs/core/bin/python -m mechforge.units $(dirname $(find evidence -name result.json) | sort) --out evidence/e021-pint/report.json

## What is checked

1. Key audit. Every numeric key whose suffix names a unit (`_m`, `_mm`, `_nm` = N·m, `_rad_s`,
   `_kg_m2`, ...) is parsed with Pint. Where the key's name states a quantity (torque, stress,
   mass, energy, force, deflection, ...), the unit must have that dimension.
2. Boundary checks. Values that crossed the SI ↔ millimetre CAD boundary, or a process boundary,
   are recomputed with Pint quantities from the request:
   - `fem_solid`: Gmsh mesh extents (from the mm STEP, scaled to m) against case dimensions;
     closed-form references recomputed with units; applied load resultant and moments.
   - `gear_cad`: tip radius measured on the STEP solid (mm) against module × (z/2 + 1) (m);
     mass = density × volume; STEP re-import volume; nominal centre distance.
   - `components`: recorded SI dimensions against the cq_warehouse table (mm) and the solid's extents.
   - `rotor_modal`: disk and rotor masses from the request geometry and density.
   - Chrono runs are SI end to end, so they get the key audit only.

## Tolerances

Same-quantity conversions: 1e-9 relative. STEP re-import volume and ROSS masses: 1e-6 relative.
Gear tip radius: the request's geometry tolerance (5 µm). Component STEP extents: 1e-6 mm.
Mesh extent across a circular section: in [0.99 d, d], since mesh nodes lie on the circle but need
not reach its extreme points. These limits only have to separate the right scale from a factor of 1000.

## First run

The first run failed 3 checks (`first-run-failures.json`): the circular-section extent check
assumed nodes reach the circle's extreme points and used 1e-6 relative; on the 4-division meshes
the extent was 1.03e-8 m short of d. The check was corrected to the one-sided range above.
No other limit was changed.

## Fault injection

`tests/test_units.py` copies committed runs and injects slips; each is caught by name:
mesh left in mm (45 failed extent checks), a reference deflection off by 1e-3, gear radius in m,
a bearing bore stored in mm under an `_m` key, rotor mass × 1000, and `torque_n` /
`stress_m` key names.

## Limits

The checks only cover what the run folders record. They prove consistent units and scale, not
that the physics is right. Unit-less numeric keys (counts, ratios, indices, table columns) are
counted and not checked.
