# E060 — typed-graph architecture grammar (E022), 2026-12-14

E022 was BLOCKED: LInK rejected (licence, CUDA, checkpoints) and LinkD's trained weights are
not public. This experiment unblocks it with a deterministic native generator built on the
project's own typed IR - no external model, no new dependency.

## Grammar

Productions over the IR port vocabulary (ir.PORTS), the vocabulary E045/E052 already evaluate:

- P1: one motor drives one rotary shaft.
- P2: a shaft drives another shaft through a gear stage, ratio from a declared integer set,
  |ratio| <= 4, chain length bounded by `depth_max`.
- P3: a shaft drives a crank, producing one pin.
- P4: a bare crank pin may carry one rod (then a slider can close it).
- P5: a bare crank pin may drive a yoke.
- P6: a pin carrying a rod may drive a slider.

An architecture is one stage chain per functional output. Chains are shared by identical
prefix, so one drive tree can feed outputs at different depths - series stage chains, which
the E045/E052 baseline cannot enumerate (its own limitation text: "separate stages for equal
ratios are not enumerated", and each output path carries at most one stage).

Every generated design is validated with `ir.check()` (typed ports, single sources, pin
consumers, acyclic tree). Deduplication is canonical over components AND connections - two
chain assignments can place identical stage components while feeding different cranks, and
those are different architectures (the components-only key missed that; the suite caught it).

## Declared gates (before the run)

Requirement `examples/synthesis.json`: motor 60 rpm; output a, slider, 360 strokes/min,
stroke 39-41 mm, load 1.5 N along its axis; output b, slider, 120 strokes/min, stroke 59-61 mm,
load 3 N along its axis; driver peak torque at most 0.5 N·m; verification tolerances pose
1e-9 and torque 1e-8 N·m; 72 samples per output cycle. Loads are sized by power: at 0.75 m/s
peak output speed, 15 N would demand ~11 W, which is why the declared loads are 1.5/3 N
(~2.3 W total). No pin-pressure gates in this experiment (declared, not silently dropped).

Frequency arithmetic: in this IR the crank turns |chain product| × motor speed, so output a
needs a chain whose product is 6 and output b one whose product is 2.

## Results

- 49 architectures generated and type-valid, 47 rejected before any simulation by the
  frequency prefilter, 2 simulated, 2 feasible and independently verified (closed-form
  kinematics + energy-method torque, the E045/E052 acceptance path): chains [-2,-3] and
  [-3,-2] for output a with [-2] shared for output b. Winner mass 0.073439 kg, driver peak
  torque 0.335 N·m, both verification failures lists empty.
- Baseline over the same requirement (`ir.search`, stage ratios [-2,-3], the same dimensional
  options): status `no_candidate` with a declared space of size 0 - no single integer stage
  in the baseline's per-path space can express ratio 6. The grammar's verified architectures
  are outside the baseline's enumerable space entirely.
- The failure record is kept: all 47 frequency rejections with their chains, and the baseline
  row is reproducible with the command below.

## Status

This is a development case, explicitly identified as such: it is authored inside this project
and is NOT one of the E026 held-out cases. It demonstrates incremental coverage over the
E045/E052 baseline, which is E022's exit language. Remaining for the exit: four-bar and rotary
converter families (with E021), more productions (branching converters, serial mechanisms),
and the predeclared held-out comparison once the owner names the benchmark sources.

## Reproduce

```powershell
build/cad/Scripts/python.exe -m mechforge.synthesis examples/synthesis.json evidence/e060-synthesis
```

Baseline over the same requirement: `ir.search` with the same requirement stripped to schema 1
(options stage_ratios [-2,-3], radius [0.02, 0.03], rod [0.08, 0.1], max_candidates 8) -
`tests/test_synthesis.py` runs and asserts that comparison.
