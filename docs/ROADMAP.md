# Roadmap

## E001 — Four-bar kinematic synthesis (initial local experiment)
- JSON requirements, analytical full-rotation feasibility and transmission-angle bound; sampled oscillation sweep; discrete exhaustive search and tests.
- Closed-form extrema independently cross-checked on the initial grid (170 designs, no acceptance disagreements). Next: promote exact constraints to synthesis acceptance, both assembly branches, adversarial cases and external solver. Record provenance, failures and solver version in reproducible experiment manifests.

## E002 — CAD generation (initial STEP roundtrip verified)
- CadQuery 2.8.0 selected because it was available in the local execution environment. Parametric Python source and STEP export; static compound with four separated layers, not a constrained CAD assembly.
- Next: native CAD joints, pins, spacers, collision sweeps and independent geometry validation. Evaluate FreeCAD if useful.

## E003 — Multibody verification
- Initial prescribed-speed inverse dynamics implemented with NumPy: analytical loop derivatives, three planar rigid bodies, four ideal revolute joints, Newton–Euler balance, gravity and output damping. Power and finite-difference checks run locally; 360/720 sample refinement test passed.
- Next: CAD-derived mass properties, pin/spacer geometry, collisions, general joint graph, external Project Chrono comparison (not available in current runtime) and forward dynamics.

## E004 — Agent loop
- Add a local CLI/tool interface for an agent such as Codex. Agent proposes specs and changes; deterministic tools accept or reject. Preserve raw execution output and bounded iterations. No API or paid execution required for the deterministic kernel. MCP is an optional adapter, not a prerequisite.

## E005 — Structural and manufacturing checks
- Evaluate CalculiX, material provenance, convergence, load cases, fatigue, tolerances and component sourcing. Validate against independent benchmarks. Physical review required before fabrication.

## E006 — Architecture synthesis
- Explore choosing among linkage, cam, gear and linear-actuator architectures from functional requirements. Compare against independent published engineering benchmark problems; report failure rates and solver coverage.

## Non-goals
- Universal mechanical engineering automation claims without evidence.
- Unvalidated safety-critical designs or autonomous fabrication.
