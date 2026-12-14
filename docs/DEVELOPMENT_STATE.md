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
| Windows suite | 161 tests, all passed, no skips, 269.2 s (cad, dynamics, structural, optimization profiles installed) |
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
| E021 IR and search | OPEN | Four-bar and rotary outputs, robust synthesis with sourced limits, independent generalization |
| E022 architecture discovery | BLOCKED | No usable proposal generator: LInK rejected, LinkD weights not public. Needs a deterministic alternative |
| E023 multiphysics | OPEN | One coupled electromechanical system with sourced motor data |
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
2. **E055-E059: sourced motor, coupled, corrected, and the controller question settled.** The
   Pololu #4742 gearmotor nameplate is cited and modelled (`mechforge/electromech.py`), with two
   independent identities. E056/E057 couple it dynamically with whole-revolution accounting
   (agreement 0.19 %); E059 runs three controller variants and settles the verdict: a stiff
   controller meets the speed band but saturates at stall and fails the energy gate, and a
   current-limited drive proves the 25 % guideline failure is structural (38 rpm against a
   90 rpm target). The motor/load decision now has the owner's mandate and a concrete lead, see
   next actions (evidence/e055-electromech, e056-electrodrive, e057-electrodrive-rev,
   e059-electrodrive-controller).
3. **E058: the shaft gets drawn, with sourced fits.** E025's recorded gap ("no shaft drawing")
   is closed for the placed shaft: `mechforge/shaft_drawing.py` draws the driven shaft from the
   accepted E053 layout with its seat positions and the full dimension chain, measured back
   with ezdxf (evidence/e058-shaft-drawing). Seat fits are sourced from ISO 286 (Ø5 k6 / Ø5 h6);
   the stepped seat geometry those fits require is still unmodelled, and material stays
   unsourced.
4. **E023 motor substitution - the live lead.** The owner authorised motor replacement. The
   sizing requirement is fixed and quantitative: peak 0.3164 N·m at 90 rpm on the crank
   (2.98 W peak, ~1.9 W mean over the sinusoidal load), armature current within the
   manufacturer's thermal guideline. maxon publishes the data Pololu lacks - rotor inertia,
   torque constant, thermal data. A first pass found maxon DCX motor data with rotor inertia
   ~0.85 g·cm² and torque constant 1.31 mNm/A (maxongroup.com "Motor Data and Operating Ranges"
   PDF) and the GPX 22 gearhead tables (4 stages: max continuous torque 1.5 N·m but only 1.6 W
   continuous power, below the ~2 W mean demand - a GPX 42 class gearhead is the candidate).
   Next: pick a concrete motor+gearhead pair from the maxon catalog with published rotor
   inertia and thermal data, model the thermal check (Rth, max winding temperature) as a
   sourced gate, and re-run the E059 variant machinery.
5. **E022 deterministic proposal generator.** Unblock architecture discovery without LInK:
   a typed graph grammar over the existing port vocabulary, with validity, mobility and
   duplicate filtering before any simulation, measured against the E045/E052 search baseline
   on held-out requirements. Keep proposal generation separate from acceptance.
6. **E026 benchmark sources.** The frozen protocol reserves source selection for the owner
   (section 6: the code-writing agent must not choose its own exam). The storage layout and
   the selection request now exist so the owner only has to point at sources.
7. **E025 stepped seats and assembly instructions.** The shaft and gears are drawn and the
   seat fits are now sourced from ISO 286 (Ø5 k6 / Ø5 h6); the modelled geometry is still one
   uniform cylinder, so the stepped seats the fits require, the assembly instructions and the
   machine package remain.
8. **E021 families.** Four-bar and rotary output ports, then robust synthesis with declared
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
