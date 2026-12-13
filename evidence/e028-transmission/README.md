# E028: integrated transmission pipeline

`python -m mechforge.transmission evidence/e028-transmission/run` takes the E015 reduction stage
requirements (`run/requirements.json`) through six steps, each an ordinary MechForge run with its own
request, result and manifest (`python -m mechforge.run verify run/<step>` is valid for all five runs):

| step | task | tool | status |
|---|---|---|---|
| 1_stage | stage_screen | native | candidate found: module 0.5 mm, 36/18 teeth, 5 mm shafts |
| 2_gears | gear_cad | CQ Gears + CadQuery | checks passed; two STEP solids |
| 3_hardware | components | cq_warehouse | checks failed: bearing 625 STEP reimport volume (same failure as E018) |
| 4_rotor | rotor_modal | ROSS | checks failed (see below); first natural frequency 53,404 rad/s |
| 5_clearance | collision_sweep | python-fcl | checks passed; certified minimum clearance 5.35 to 12.85 µm over the three centre-distance cases |
| 6_units | units audit | Pint | checks passed on all five runs |

Outputs: `run/report.md` (engineering report), `run/bom.json`, `run/pipeline.json` (step statuses and
manifest hashes), the STEP files under `run/2_gears/cad` and `run/3_hardware/cad`.

Environment: core and CAD steps in `/home/claude/venvs/cad` (Python 3.13, cadquery 2.8.0, cq_gears,
cq_warehouse 0.8.0, python-fcl, Pint 0.26.2); ROSS 3.0.0 in the mamba env `mf-structural`.

## Rotor checks: why they fail and what that means

The rotor run reuses the E020 checks and tolerances unchanged (rest frequency within 1 % and 2 % of the
native Euler-Bernoulli FE model, 1X critical speed within 0.5 % of the rest frequency). They were set for
the E020 slender shaft (L/d = 30); this driven shaft is 30 mm long and 5 mm thick (L/d = 6).
`diagnostics/rotor_effects.py` reran the same request with modelling terms switched off
(`diagnostics/rotor_effects.out.json`):

| variant | mode 1 vs native | mode 2 vs native | critical vs rest |
|---|---|---|---|
| as run (shear + gyroscopic) | 2.96 % | 8.07 % | 0.96 % |
| no shear | 0.54 % (pass) | 2.61 % | 1.05 % |
| no gyroscopic | 2.96 % | 8.07 % | 2.5e-9 (pass) |
| neither | 0.54 % (pass) | 2.61 % | 1.2e-9 (pass) |

So the gap to the native model is mostly Timoshenko shear, which the native Euler-Bernoulli reference
lacks, and the critical-speed shift is gyroscopic stiffening from the shaft and gear. Mode 2 still
differs by 2.6 % with both off, which these runs do not explain. The run stays recorded as failed; the
tolerances were not changed. For the design question the margin is large either way: 53,404 rad/s is
about 510,000 rpm against 180 rpm in service, with rigid bearings assumed (1e10 N/m).

## Not done

- Solid FEM of the shafts: `fem_solid` has no simply supported point-load case, so the native beam screen
  in step 1 is the only shaft check.
- FCL continuous collision is off (`ccd_steps` 0) because it gave false contacts in E022.
- No catalogue bearing rating is compared: cq_warehouse withholds C; only the required C (267.5 N) is given.
- No fatigue, gear rating to ISO 6336 or AGMA 2001, fits, housing, lubrication or tolerances.
- Densities and moduli are assumed constants, not material grades. Not a manufacturing-ready design.

## Second run (`run2`, after E029)

Same requirements, with the bearing exported as separate solids and the rotor checked against a native
Timoshenko model instead of Euler-Bernoulli (evidence/e029-bearing-step). All six steps pass. The first
run above stays as executed.
