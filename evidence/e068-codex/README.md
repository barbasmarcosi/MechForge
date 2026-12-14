# E068 — Interactive Codex session on the local engineering MCP

The active Codex session read the local MCP tool list and used its stdio client with
`stage_screen` and `beam_fem` allowlisted and three executions. Codex chose each tool call
in response to the previous output. The [JSON-RPC log](mcp-log.jsonl) records calls and responses.

1. The initial 4 mm bore produced no candidate with the declared 180 rpm, 0.31668 N·m load and −2 ratio.
2. After observing deflection, nominal stress and rim failures, Codex expanded only the bore options
   within the declared catalogue of sizes. The runner found a 5 mm bore, 0.5 mm module and 36/18 teeth.
3. Codex mapped the selected driven shaft to a 20-element simply supported beam under its resultant
   midspan force. Beam FEM gave 1.02980986069543e-5 m deflection, within 8.09e-12 relative of the
   stage screen under the same Euler–Bernoulli assumptions.
4. All three manifests verified. The fourth execution attempt received `budget_exhausted`.

This uses an internal development requirement. It demonstrates model-directed execution and a
bounded repair with a deterministic verifier. A matched comparison of agent and scripted
workflow cost and coverage remains open.
