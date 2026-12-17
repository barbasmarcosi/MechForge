# Development state

Checkpoint for resuming work without repeating finished steps. Audit the tree before
trusting any line here: this file records what was verified, not what was intended.
Milestone obligations live in [ROADMAP](ROADMAP.md); per-requirement status, evidence keys
(V) and limitations (L) live in [ROADMAP_TRACEABILITY](ROADMAP_TRACEABILITY.md),
[VALIDATION_MATRIX](VALIDATION_MATRIX.md) and [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md).

## Consolidation on 2026-12-14

Started from `db26c2b` on `external-tools-integration`. All seven local backends were available
with the documented Windows profiles. Evidence and source hashes for the changes are in V65–V68.
The consolidation suite passed 175 tests in 342.860 s with no skips. Two benchmark scoring tests
added during the run passed separately.

| Work | Evidence | Open obligation |
|---|---|---|
| Shared drive characteristic and reduced-coordinate adaptive startup | V65 retains the unstable RK4 run, two agreeing implicit runs, and the zero-rotor comparison | Sourced controller, braking and duty limits, longer loaded runs and independent coupled validation |
| Requirements-to-Machine v1 | V66 connects one planar family to CAD, a proxy assembly and BOM, and two matched Chrono comparisons. V69 runs bounded redesign and retains both independent failures | Typed synthesis to physical assemblies and translation to structural and drive verifiers |
| Continuous rotary output in typed synthesis | V67 combines a signed rotary requirement and a linear output in one graph | More output families, robust synthesis and physical constraints |
| Interactive Codex on the local MCP | V68 records a failed proposal, a bounded revision, a beam FEM comparison and budget exhaustion | Matched assisted and unassisted evaluation on unseen cases |
| Independent benchmark intake | Protocol-v1 runner and per-case scoring are present | Owner or independent evaluator selects five distinct sources, including at least three held out. Process-tree peak memory remains uninstrumented |

After consolidation, nine focused machine and compiler tests passed for the bounded-redesign change.

E070 extends the same task with branching typed synthesis, STEP from analytic mass proxies and
per-body load records. The Chrono force gate now includes the guide and slot joints. The
transferred loads balance each body over one sampled cycle and stay traceable to the packaged
graph. Moving from these idealized forces to structural acceptance still requires validated
application surfaces, physical supports, sourced materials and converged FE. [E070 evidence](../evidence/e070-typed-machine/)
The focused E070 checks passed 35 tests across machine packaging, the legacy compiler, typed
synthesis, Chrono, benchmark scoring and load transfer.

E071 added Gmsh and CalculiX verification downstream of E070. The two rectangular rods passed
nominal midsection stress and mesh refinement checks under equilibrated loads derived from their
sampled dynamics. E072 makes the same solver comparison a required gate in a single machine run.
Physical pin contact, real section details and fatigue remain open.
[E071 evidence](../evidence/e071-link-fem/) · [E072 evidence](../evidence/e072-structural-machine/)
The focused regression covered 14 tests across machine stage gating, the solid worker and
the structural load integration.

E073 models the E053 driven-side journals, reliefs, single shoulder and removable spacers with
STEP and measured DXF artifacts. The two-shoulder variant traps the gear. The narrower spacers fail
the retained contact-area limit. The accepted nominal profile is screened with its stepped diameters.
The fit envelope still needs actual bore limits and an installation process, and hardware retention
and real shoulder stresses remain open. Seven focused shaft, drawing and axial tests passed.
[E073 evidence](../evidence/e073-stepped-shaft/)

E074 verifies a nominal axial order for both E073 shafts and teaches the runner to retain a
STEP witness for a conflicting order. E075 connects the blocked fit envelope to the archived
nominal gear sweep. The ideal bore interval is about 1.144 µm wide; the declared entry and
radial error scenarios exhaust it. Production tolerances and a qualified installation process
remain open. Eleven focused installation, axial layout and fit-budget tests passed.
[E074 evidence](../evidence/e074-axial-install/) · [E075 evidence](../evidence/e075-fit-budget/)

E076 checks three archived center distances against a combined 2 µm diametral
entry margin and 1 µm relative radial error. At 13.520 mm the sufficient bore window
is 4.704 µm wide and the rebuilt 62-solid STEP passes the nominal axial sequence.
The original two smaller centers have empty windows. Installed alignment under
load and retention remain open. Eight focused gear-center, bore-budget and axial
installation tests passed. [E076 evidence](../evidence/e076-gear-center-redesign/)

## Platform consolidation on 2026-12-15

The roadmap now sets separate exits for platform capabilities, development
references and physical validation. E077 removes the typed platform's integer
ratio bound and carries the same explicit horizon through synthesis, the native
solver, Chrono and load transfer. Two machine runs pass the computational gates
with a six-turn rational branch period and a 1.25 s real-ratio rotary window.
CAD still uses mass proxies. Reusable physical materialization and independent
E026 source selection remain open. [E077 evidence](../evidence/e077-transmission-horizons/)

E078 gives projected and distance-based interface checks a shared load-envelope
contract. The gear reference reports insufficient data because loaded feature
poses and deformation remain unverified. An analytical guide fixture gives a
36.000 µm sufficient bound in one envelope and an unresolved 11.000 µm bound
against 30 µm in the other. Three focused tests passed.
[E078 evidence](../evidence/e078-functional-clearance/)

E079 records sampled resident process-tree memory in the E026 score. The
Windows probe includes an allocating grandchild. The frozen protocol and
independent case intake are unchanged. [E079 evidence](../evidence/e079-benchmark-memory/)

E080 propagates typed material identity and density through synthesis, CAD,
Chrono, and the BOM. In the branch reference the required solid FEM checks
the same rod identity and density. Both machine runs pass, with synthetic
constitutive inputs and idealized geometry. Catalog material selection and
physical hardware models remain open. [E080 evidence](../evidence/e080-typed-materials/)

The consolidation suite through E078 passed 204 tests with all configured
profiles and no skips. The regression on the changes through E080 passed
52 focused tests across the benchmark, typed synthesis, IR, legacy
transmission, machine packaging, link FEM and clearance.

E081 materializes a reusable paired-rail subassembly from typed prismatic
joints. It reuses the moving STEP, checks the rigid axial gap over the
continuous stroke, and maps sampled joint wrenches to the rail surfaces.
Two configurations passed and a reduced-gap configuration failed the
mandatory geometry gate. Fourteen focused tests passed. Contact and
support compliance remain open. [E081 evidence](../evidence/e081-linear-guides/)

E082 adds symmetric spindle and plain-sleeve materialization. Moving journal
mass and inertia feed synthesis and Chrono before STEP readback. The paired
sleeve recipe passes on a motor and a transmission stage; reduced sleeve
clearance fails the required radial fit. The result carries sampled ideal
radial loads at both sleeve stations. [E082 evidence](../evidence/e082-rotary-supports/)

E083 places verified support groups in one reference frame and checks continuous
nominal separation across their motion. The combined assemblies re-import six
solids. The slider and yoke placements pass and a coplanar placement shows
124.350 mm³ of measured interference. The evidence covers materialized support
groups within their declared travel. [E083 evidence](../evidence/e083-support-layout/)

E084 enumerates declared axial placements under a candidate budget and
minimizes axial span among candidates passing the same support gates.
The yoke selects 37 mm over another verified 41 mm layout. The slider
retains a measured collision, an unresolved envelope and its verified
37 mm layout. [E084 evidence](../evidence/e084-support-search/)

The full regression through E082 passed 215 tests with all configured
profiles and no skips. After composing the support layout and its search,
21 focused tests passed across machine packaging, supports, planar loads
and typed materials.

E085 checks two-station support response under declared whole-travel load
envelopes after E078 dimensional fit verification. E086 uses those motion
allowances to check every represented part, including the crank and rod.
Two machines pass, a crank-to-spindle collision is measured and an
inconclusive loaded clearance remains pending. The eight runs and 29
focused tests verify the computational paths with synthetic fixture data.
[E085 evidence](../evidence/e085-support-response/) · [E086 evidence](../evidence/e086-assembly-clearance/)

E087 adds STEP pins, bosses and paired bores for moving revolute joints.
The crank-to-rod and rod-to-slider layouts verify their local fits and
their nine-solid assembly. Both undersized bores produce measured
overlap. Eighteen focused regression tests passed. The detail uses
the previous rigid-body solution and declared deviations.
[E087 evidence](../evidence/e087-joint-pins/)

E088 re-imports E087 plates and pins to build the detailed dynamic graph
and rechecks its torque and support reactions with Chrono. Two cases
verify. A tighter guide cap passes the nominal model and fails its
detailed replay. Seventeen focused tests passed.
[E088 evidence](../evidence/e088-detailed-dynamics/)

E089 verifies preliminary pin stress demands with transferred joint forces
and measured engagement. Both synthetic joints pass their declared limits.
A reduced bending allowable rejects an otherwise verified assembly.
Twenty-three focused tests passed through E089.
[E089 evidence](../evidence/e089-pin-strength/)

E090 evaluates converter and transmission alternatives from one functional
planar output. The free request selects a yoke and a required crank-to-rod
pin selects a slider. A yoke-only domain with the incompatible joint
requirement is infeasible in its grid.
[E090 evidence](../evidence/e090-architecture-discovery/)

E091 adds a crank pin and measured slot clearances to the typed yoke.
Two guide orientations pass assembly, detailed dynamics and load checks.
The enlarged pin produces measured overlap and blocks the replay.
[E091 evidence](../evidence/e091-slot-pin/)

E092 retries complete physical verification within an explicit candidate
budget. A force-cap rejection on the first rod is recovered by the second
candidate. Removing that second attempt produces budget exhaustion and no
winner. Thirty-three focused tests passed through E092.
[E092 evidence](../evidence/e092-complete-candidate-search/)

## Historical checkpoint, 2026-12-13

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
| E021 IR and search | OPEN, narrowed | Four-bar rocker family done (E061); V67 adds continuous rotary outputs. Robust synthesis and independent generalization remain open |
| E022 architecture discovery | OPEN, UNBLOCKED | Grammar implemented and verified on development cases (E060, E061); more productions, and the held-out comparison remain |
| E023 multiphysics | OPEN, narrowed to sourced-data residuals | See V62, V63 and V65. Controller ratings, overload duration and longer settled runs remain open |
| E024 agent | OPEN | Scripted MCP (V40) and an interactive Codex demonstration (V68). Matched evaluation remains open |
| E025 deliverables | OPEN | Shaft model and drawing, fits and tolerances, assembly instructions, machine package |
| E026+ benchmarks | OPEN | Protocol and runner exist. Independent source selection remains open |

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
2. **E060–E063.** The typed grammar adds series stage chains and a four-bar rocker.
   The 111:1 E062 drive was rejected at 11,700 rpm against a 10,000 rpm gearhead limit.
   The 62:1 E063 run passes nominal static demand, rejects double demand, and still fails
   the coupled startup speed and refinement gates. See the preserved V62 and V63 records.

3. **E058: the shaft gets drawn, with sourced fits.** E025's recorded gap ("no shaft drawing")
   is closed for the placed shaft: `mechforge/shaft_drawing.py` draws the driven shaft from the
   accepted E053 layout with its seat positions and the full dimension chain, measured back
   with ezdxf (evidence/e058-shaft-drawing). Seat fits are sourced from ISO 286 (Ø5 k6 / Ø5 h6);
   the stepped seat geometry those fits require is still unmodelled, and material stays
   unsourced.
4. **E064 and V65.** The E064 prepared request specifies a 35:1 gearhead with a declared 0.90
   efficiency. The note now matches that configuration. V65 declares a separate 35:1 run at
   0.81 and compares RK4, Radau and BDF using the same loads, controller and time budget.
   Radau and BDF resolved the short coupled transient with reflected rotor inertia.
5. **E026.** The owner or independent reviewer must preregister the benchmark sources and
   splits using the frozen protocol.

6. **E025 stepped seats and assembly instructions.** The shaft and gears are drawn and the
   seat fits are now sourced from ISO 286 (Ø5 k6 / Ø5 h6); the modelled geometry is still one
   uniform cylinder, so the stepped seats the fits require, the assembly instructions and the
   machine package remain.
7. **E019 assembled linkage hardware.** Pins, keys, guides and retainers over the placed
   layout, plus assembly-derived dynamics with the placed linkage masses.
8. **E021 families.** Extend verified typed graphs into the packaging path and add robust synthesis with declared uncertainty.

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
work, confirm `python -m mechforge.backends` reports seven available backends, and run focused tests before changing behaviour. Reserve the full suite for consolidation. Record every new experiment as a numbered `evidence/eNNN-*` folder with a
declaration README written before the run, and update this file, the roadmap state lines and
the traceability rows in the same commit as the evidence.
