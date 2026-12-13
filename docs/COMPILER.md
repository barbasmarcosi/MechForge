# E010 — Component-chain compiler

The compiler enumerates a bounded grammar: zero to two ideal integer-ratio angular stages followed by a Scotch yoke or centered slider-crank. It constructs bodies, joint incidence, anchors and initial poses, computes mass and polar COM inertia from CAD solids, and sends the resulting graph to the existing E008/E009 solver. Sample resolution scales with total ratio. All operating cases must pass the supplied sampled constraints; coarse passes ranked by moving proxy mass and worst torque; selected candidates checked at double resolution.

Inputs use SI; see mechforge/compiler_examples.py. Up to 48 candidates, four load cases, 72–360 initial samples per output cycle. Example:
```sh
python -c "import json; from mechforge.compiler_examples import requirements; print(json.dumps(dict(schema_version=1,task='compiled_chain',spec=requirements())))" > request.json
python -m mechforge.run execute request.json --out build/compiler-001
python -m mechforge.run verify build/compiler-001
```

## Evidence
Four requests, 12 candidates each, two operating conditions 60 rpm/10 N and 90 rpm/15 N, stroke 39–41 mm, two radii, one rod length, two converters and zero to two -2 stages. With minimum peak speed 0.1/0.2/0.4 m/s and torque limit 2 N*m, 6/4/2 coarse passes; selected slider-crank radius 0.02 m with 0/1/2 stages, proxy mass 0.013876088417786786 / 0.02744776868129469 / 0.0410194489448026 kg and worst sampled torque 0.3166347925893861 / 0.6333612626923021 / 1.2674559454928411 N*m. At speed requirement 0.4 m/s and torque cap 0.5 N*m, no candidate. Five individual solids and a compound STEP roundtrip verified for two-stage winner, compound volume 15192.38849807315 mm³. Six new tests passed; eleven E008/E009 tests rerun successfully in separate batches. Full older regression suite not available due DNS clone failure. A combined run hit the runtime limit; the selection test was reduced to one operating case and one converter, while the full 48-candidate experiment was executed separately. CadQuery 2.8.0, NumPy 2.3.5.

## Limits
The compiler is a bounded chain grammar, not arbitrary topology invention. Explicit illustrative density, dimensions and loads; proxy shapes only. Ideal ratios, no actual gears, pin/contact dynamics, bearings, housing, supports, real shaft arrangement or certified mass of a complete transmission. STEP output uses illustrative separated Z layers, not physical collision-verified assembly. Sampled thresholds are not guaranteed continuous bounds. No structural or external validation.
