# E036: CAD gear masses fed back into the assembly screen

Status: EXECUTED. Replacing the E015 annulus estimate with the CQ Gears CAD masses changes the gear
masses by 1.3% and 3.5% and the startup result by less than 1e-5 rpm. The decision does not change:
the same 5 mm bore candidate passes every gate in both runs.

## What changed in code

`assembly_screen` takes an optional `gear_properties` list: mass and polar inertia per gear, keyed
by teeth, bore, module, width and density, with a source string. When it is given, each gear must
match exactly one entry or the candidate fails with an error; the annulus estimate is never mixed
in. Without it, behaviour is unchanged (E015). Test: `tests/test_assembly.py`.

## Runs

`run_e036.py` runs the E015 assembly request twice, restricted to the 5 mm bore (the only bore the
E028 CAD gears exist for): `annulus/` (E015 model) and `cad/` (CAD values from
`evidence/e028-transmission/run2/2_gears/result.json`, SHA-256 recorded in each source string).
Both run folders verify valid.

| quantity | annulus | CAD | change |
|---|---|---|---|
| driver gear z36 mass | 7.374 g | 7.281 g | −1.26% |
| driven gear z18 mass | 1.381 g | 1.332 g | −3.52% |
| driver body inertia (gear + shaft) | 3.361e-7 kg·m² | 3.319e-7 kg·m² | −1.24% |
| crank body inertia (gear + shaft + crank) | 3.993e-7 kg·m² | 3.988e-7 kg·m² | −0.14% |
| moving mass | 31.879 g | 31.738 g | −0.44% |
| startup final speed (refined step) | 73.52916 rpm | 73.52917 rpm | +5e-6 rpm |
| factored mesh force (tangential, radial) | 105.56 N, 38.42 N | same | 0 |

The annulus model overestimates both gears: it fills the tooth space up to the pitch circle, and
the CAD solid has teeth above and gaps below it. The mesh forces come from the ideal load cases,
which these masses barely affect at this size. The startup is dominated by the external load and
motor, so a 1% gear inertia change is invisible.

This closes the mass part of E018 for one stage. Not done: load feedback from the CAD assembly
(contact forces, bearing reactions) and bores other than 5 mm (no CAD for them).

Files: `run_e036.py`, `summary.json`, `annulus/`, `cad/`.
