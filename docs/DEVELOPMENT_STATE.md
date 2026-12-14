# Development state

Checkpoint for resuming work without repeating finished steps. Audit the tree before
trusting any line here: this file records what was verified, not what was intended.
Milestone obligations live in [ROADMAP](ROADMAP.md); per-requirement status, evidence keys
(V) and limitations (L) live in [ROADMAP_TRACEABILITY](ROADMAP_TRACEABILITY.md),
[VALIDATION_MATRIX](VALIDATION_MATRIX.md) and [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md).

## Current state, 2026-12-13

| Item | Value |
|---|---|
| Working branch | `external-tools-integration`, ahead of `main` |
| `main` | fast-forwarded to the Windows conda backend commit |
| Windows suite | 171 tests, all passed, no skips, 319.2 s (cad, dynamics, structural, optimization profiles installed) |
| Linux suite | 124 tests, all passed, 165.9 s, at the revision of [integration status](INTEGRATION_STATUS.md) |
| Backends available | 7 of 7 with only `MECHFORGE_ENV_ROOT` and the cad/optimization interpreter variables |
| Highest experiment recorded | E053 (axial packaging), integrated |
| Optional profiles installed here | cad, optimization, mf-dynamics, mf-structural, mf-freecad, mf-modelica, mujoco, fmi, cad2, blender |

Profiles are reached without an activation script: `MECHFORGE_ENV_ROOT` resolves
`envs\mf-<p>\python.exe` on Windows and `envs/mf-<p>/bin/python` elsewhere, and workers get
the interpreter folder plus the existing `Library\bin` and `Library\mingw-w64\bin`. See
[Windows profiles](WINDOWS_PROFILES.md).

## Last progress

1. **Windows conda discovery in the backend seam.** `backends.interpreter` resolves the
   Windows layout and `backends._profile_path` adds the two conda `Library` folders when
   they exist. Fixed `run_worker_loop`, which had been starting the pymoo loop worker with
   no profile folder at all. Four tests in `tests/test_backends_environment.py` need no
   installed profile.
2. **E053 integrated.** `mechforge/axial_stage.py` places the E028 stage axially, checks
   pairwise common volume, re-runs both shaft screens at the resulting stations and
   round-trips the STEP. The coplanar bearing layout is rejected at 62.25 mm³ per pair and
   kept with its STEP; the staggered layout passes 28 pairwise checks and re-imports 60 of
   60 solids (evidence/e053-layout). A test holds the committed report to its own artifact
   and source hashes.
3. **E054: the linkage gets an axial place.** `mechforge/linkage_layout.py` puts the E043
   linkage (crank, rod, slider) beside the stage with declared planes, certifies the free
   span between gear face and bearing inner face, and measures exact common volume and
   distance at sampled poses, using the pose-independent axial separation as a lower bound
   for pairs in different bands. The coplanar default is rejected at 889.646 mm³; the
   stacked layout (2.8 / 6.4 / 10.0 mm faces) passes with 0 common volume and a 0.6 mm
   bound (evidence/e054-linkage-layout). This is the first answer to "where does the linkage
   sit along z", which E043 and E044 had to leave open.

## Milestone state

| Milestone | State | What is missing for its exit |
|---|---|---|
| E017 backends | OPEN, exit met for PyChrono | Geometry provenance across backends; the typed IR extension is now the live part |
| E018 assemblies | OPEN | Retainers, spacers, supports and housings not placed; fits are nominal; no sourced ratings |
| E019 dynamics, contact | OPEN | Clearance is sampled, not a continuous guarantee; pin, key, guide and retainer hardware absent; FCL CCD stays rejected |
| E020 structural | OPEN | Sourced material grades, fatigue, bearing and gear ratings (`R20c` BLOCKED) |
| E021 IR and search | OPEN, narrowed | Four-bar rocker family done (E061); continuous-rotation outputs, robust synthesis with sourced limits, independent generalization |
| E022 architecture discovery | OPEN, UNBLOCKED | Grammar implemented and verified on development cases (E060, E061); more productions, and the held-out comparison remain |
| E023 multiphysics | OPEN, narrowed to sourced-data residuals | Substituted maxon drive meets every declared gate with sourced inertia and thermal data (E062); remaining: controller hardware, longer settled runs |
| E024 agent | OPEN | The loop runs with a scripted client; a language-model run is not authorized and not executed |
| E025 deliverables | OPEN | Shaft model and drawing, fits and tolerances, assembly instructions, machine package |
| E026+ benchmarks | OPEN | No source selected; only the frozen protocol exists |

Every strategic milestone is still open. Do not read "exit met" as a closed milestone
where the table lists missing obligations.

## Known problems and blocks

- **No sourced component data.** Bearing and gear ratings, material grades, fatigue data and
  load factors are withheld rather than invented. `R20c` is blocked on data, not on code.
- **FCL continuous collision is rejected** (evidence/e031-fcl-ccd). Do not re-enable it
  without translation-invariance evidence. Sampled distance sweeps are discrete checks, not
  continuous proofs.
- **E039 seed 14** fails the declared hypervolume gate and stays recorded.
- **STEP bytes are not reproducible** across runs: OCCT writes export metadata. Recorded
  hashes pin committed artifacts; the numeric report is what a rerun reproduces.
- **Windows Application Control** blocks some unsigned native libraries (conda scipy
  `_linalg_pythran`, scikit-learn 1.10.0, MuJoCo 4.1.0, build123d OCP, FreeCAD post-link).
  Nothing was done to bypass it. See [Windows profiles](WINDOWS_PROFILES.md).
- **No physical measurements.** Every result in the repository is computational.

## Next actions, in order of impact

1. **E019 assembled linkage.** E054's axial bounds are cycle-continuous for separated pairs;
   the remaining work is the hardware the plates need (pins, keys, guides, retainers) and a
   clearance check of the linkage against the shaft and supports it now sits beside, plus
   assembly-derived dynamics with the placed linkage masses.
2. **E060/E061/E062: architecture grammar, four-bar family, and the sourced motor substitution.**
   `mechforge/synthesis.py` implements the typed-graph grammar with series stage chains, prefix
   sharing and evaluation through the IR's own measure/verify path; E061 adds the four-bar
   rocker converter to the IR and the grammar (solver-vs-closed-form pose 7.5e-13). E062
   resolves the E023 motor/load decision the owner mandated: the substituted maxon DCX 22 L +
   GPX 22 UP drive, with sourced rotor inertia and thermal data, meets every declared gate on
   the unchanged E043 requirement - static screen at 0.307 A / 26.2 °C winding, coupled
   transient with no failures (93.0 rpm, agreement 0.07 %, adiabatic winding 25.0 °C)
   (evidence/e060-synthesis, e061-synthesis-rocker, e062-electromech-maxon). The Pololu record
   stays as the documented incompatibility.
3. **E058: the shaft gets drawn, with sourced fits.** E025's recorded gap ("no shaft drawing")
   is closed for the placed shaft: `mechforge/shaft_drawing.py` draws the driven shaft from the
   accepted E053 layout with its seat positions and the full dimension chain, measured back
   with ezdxf (evidence/e058-shaft-drawing). Seat fits are sourced from ISO 286 (Ø5 k6 / Ø5 h6);
   the stepped seat geometry those fits require is still unmodelled, and material stays
   unsourced.
4. **E064 controller tuning - partially blocked on solver stiffness, precise state recorded.**
   The re-dimensioned maxon drive passes the static screen completely (E063: the E043 crank
   demand and its double). The coupled mechanism-level transient is blocked at the declared
   step budget: with the SOURCED reflected rotor inertia (9.82e-8 x 62^2 = 3.8e-4 kg·m²) and
   the gearhead-capped torque, the motor spin-up lasts ~0.2 ms while the solver's step is
   1.2-2.4 ms - the RK4 angular-step guard trips ('Angular step too large'). Declared paths
   forward: (a) timescale separation - run the mechanism transient at prescribed speed and
   verify the motor spin-up analytically with the sourced mechanical time constant (3.17 ms,
   ~380x faster than the 1.2 s mechanism run); (b) motor-side simulation at motor dt.
   `actuation.motor_model` now accepts zero rotor inertia for the timescale-separated mode,
   `electromech.drive` accepts `rotor_inertia_mode: mechanism_only`, and
   examples/electromech-maxon-tuned.json holds the prepared request with three controller
   variants.
    variants. Executed result of the prepared modes: mechanism_only is not integrable (the
    crank link alone carries 1.3e-7 kg*m2, so any gearhead-capped torque trips the
    angular-step guard), and the reflected mode at dt 1.2 ms with proportional control
    chatters - the discrete stability bound is gain x dt / J_reflected < 2, i.e. gain
    <= 0.63 with the sourced 3.8e-4 kg*m2, while the 5 % speed band needs gain >= 0.67
    (droop = peak load / gain). The declared resolution is a PI drive law; that controller
    change is the next implementation step. The E023 residual list (controller hardware,
    longer settled runs, physical measurements) still stands.
   grammar runs against them under the frozen protocol; until then it stays on declared
   development cases.
6. **E025 stepped seats and assembly instructions.** The shaft and gears are drawn and the
   seat fits are now sourced from ISO 286 (Ø5 k6 / Ø5 h6); the modelled geometry is still one
   uniform cylinder, so the stepped seats the fits require, the assembly instructions and the
   machine package remain.
7. **E019 assembled linkage hardware.** Pins, keys, guides and retainers over the placed
   layout, plus assembly-derived dynamics with the placed linkage masses.
7. **E021 families.** Four-bar and rotary output ports, then robust synthesis with declared
   uncertainty.

`benchmarks/SELECTION_REQUEST.md` is the E026 intake: the frozen protocol reserves source
selection for the owner, and the request states exactly what a proposal must contain so a
run can start the moment sources are named.

## Reproduction

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
$env:MECHFORGE_PYTHON_CAD = (Resolve-Path build/cad/Scripts/python.exe).Path
$env:MECHFORGE_PYTHON_OPTIMIZATION = (Resolve-Path build/optimization/Scripts/python.exe).Path
python -m mechforge.backends                      # all seven backends available
build/cad/Scripts/python.exe -m unittest discover -s tests
python -m mechforge.audit_evidence                # manifest integrity over evidence/
build/cad/Scripts/python.exe -m mechforge.axial_stage evidence/e028-transmission/run2 examples/axial-stage.json OUT
build/cad/Scripts/python.exe -m mechforge.linkage_layout evidence/e028-transmission/run2 examples/linkage-layout.json OUT
```

Focused work is faster: run only the modules a change touches, then the full suite at a
consolidation point. Optional-dependency tests skip when their profile is absent, and a skip
is not a pass.

## Continuation checkpoint

Start from `external-tools-integration`. Verify `git status` is clean apart from intentional
work, confirm `python -m mechforge.backends` reports seven available backends, and run the
suite before changing behaviour. Then take the first item of the next-actions list that is
not blocked. Record every new experiment as a numbered `evidence/eNNN-*` folder with a
declaration README written before the run, and update this file, the roadmap state lines and
the traceability rows in the same commit as the evidence.
