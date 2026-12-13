# Agent execution contract v1

See [IR synthesis](IR_SEARCH.md) for the `ir_search` and `ir_refine` envelopes,
including exact stroke prefiltering, nominal pressure gates, budget accounting
and transfer to an independently executed dynamics backend.

An external agent may translate a human functional requirement into a JSON request, but must not invent unspecified loads, materials, constraints or evidence. Ask or clearly label assumptions. The agent may invoke only documented solver tasks; it must not label candidate_found as physical validation.

Request envelope: {"schema_version":1,"task":"linear_reciprocation","spec":{...}}. Fill spec from examples/reciprocation.json or examples/reciprocation-asymmetric.json. For fourbar_integrated use examples/pipeline.json. Both are bounded deterministic searches; task selection is not automatic for arbitrary natural language.

Create a request using Python:
```sh
python -c "import json; print(json.dumps(dict(schema_version=1,task='linear_reciprocation',spec=json.load(open('examples/reciprocation.json')))))" > request.json
python -m mechforge.run execute request.json --out build/run-001
python -m mechforge.run verify build/run-001
```

Output: request.json (canonicalized input), result.json (all candidate rejection reasons and winner), manifest.json (task, status, versions, source SHA-256, artifact SHA-256, limitations), and cad/assembly.step when applicable. Status candidate_found or no_candidate; no_candidate is a valid bounded search result, not proof of impossibility. CLI exit 0 for completed execution, 1 for failed artifact integrity verification, 2 for handled input/solver errors. Solver exceptions do not publish a run folder; agent should preserve stderr separately. Existing run folders are rejected in normal single-process use. Use distinct run IDs; concurrent writes to the same path are unsupported.

Agent loop: propose a bounded request, execute, inspect failures, revise only permitted parameters, keep each request and manifest, stop on budget or candidate. Do not silently relax hard requirements. Verification checks artifact integrity against a local unsigned manifest; it does not authenticate the manifest or independently prove correctness. No agent runtime, Codex authentication, MCP server, or model calls are implemented by this interface. No paid services.

## E008/E009 extension
Two additional tasks: planar_graph (spec from examples/planar-geared-yoke.json; status graph_solved, not design acceptance) and graph_search (spec generated from mechforge.graph_search_examples.requirements; status candidate_found or no_candidate). Both use NumPy. For planar_graph, result retains all sampled positions, velocities, accelerations and constraint multipliers; graph_search retains all candidate case summaries/rejection reasons and selected graph. Neither emits CAD. Source hashes include actual solver dependencies. The original two task routes remain unchanged. Example:
```sh
python -c "import json; from mechforge.graph_search_examples import requirements; print(json.dumps(dict(schema_version=1,task='graph_search',spec=requirements(True))))" > request.json
python -m mechforge.run execute request.json --out build/graph-search-001
python -m mechforge.run verify build/graph-search-001
```
A solved graph is not an accepted engineered design. No model or Codex calls were performed.

## E010 extension
`compiled_chain` takes the request spec from mechforge.compiler_examples.requirements. It preserves all candidates, the selected graph, CAD mass properties and individual/compound STEP proxies in the run manifest. Uses CadQuery and NumPy; no real gear geometry or physical assembly validation. See docs/COMPILER.md.

## E011 extension
`forward_graph` accepts the spec defined in docs/FORWARD.md and returns trajectory_solved with complete time history, energy balance and source hashes. No candidate acceptance or real motor validation implied.

## E012 extension
`physical_screen` uses mechforge.physical_examples.example; returns candidate_found/no_candidate, original compiler candidates, gear geometry/load screens, motor envelopes and refined startup trajectory. Does not emit STEP or certify physical components. See docs/PHYSICAL_SCREEN.md.

## E013 extension
`shaft_screen` accepts explicit static shaft specification (see mechforge.shaft_examples.example), returns diameter candidates, support reactions, nominal stress/deflection and basic rating requirement. Does not automatically validate the E012 drivetrain or emit CAD.

## E014 extension
`stage_screen` accepts stage load report, gear options, shaft support parameters for driver/driven, and nominal diameter options. Returns geometry and isolated shaft screens with common bore. No CAD or complete drivetrain verification.

## E015/E016 extensions
`assembly_screen` and `beam_fem` inputs are documented in docs/ASSEMBLY_AND_FEM.md. Both preserve source and artifact hashes. `beam_solved` indicates numerical solution only. `assembly_screen` performs a bounded local equivalent-model search, not a physical assembly certification.

## E017 extension
`external_dynamics` accepts `examples/external-dynamics.json` (complete request). Requires optional `requirements-external.txt`; returns `comparison_passed` or `comparison_failed` for a completed numerical comparison, not physical candidate acceptance. Both trajectories, ten explicit tolerance gates, backend versions and module availability are retained. See `docs/EXTERNAL_DYNAMICS.md`. Missing dependency or solver exception uses the existing CLI stderr/error path; no success artifact is published.

## Tasks backed by external tools
`chrono_dynamics`, `gear_cad`, `components`, `fem_solid`, `rotor_modal`, `collision_sweep`, `symbolic_crosscheck` and `complementary_checks` call a tool in another interpreter ([execution profiles](EXECUTION_PROFILES.md)). If the profile is missing the run still completes with a status such as `backend_unavailable`, which is not a failed design check and not a pass. The run status comes from the result's `summary`: `checks_passed` or `checks_failed` with `failed_checks` naming every failed comparison, except `chrono_dynamics`, which reports `comparison_passed` or `comparison_failed` with `failed_metrics`. The manifest also records the worker's SHA-256 and the tool versions it reported.

## Search with pymoo in the loop (E039)
`stage_moo` takes a stage spec, a grid of modules, driven teeth and bores, pymoo settings (seeds, population, generations) and optional tolerances. pymoo NSGA-II runs in the optimization profile as an ask/tell worker over JSON lines (`mechforge/workers/pymoo_loop.py`); every point it asks for is evaluated by the native stage screen in this interpreter, and every request is kept. With a `reference`, the whole grid is enumerated and each seed's front is scored by hypervolume ratio; status `checks_passed` or `checks_failed`. Without it, status `front_found`. No optimality claim.

## MCP adapter for agents (E040)
`python -m mechforge.agent_mcp WORKSPACE --tasks stage_screen,beam_fem --max-runs 6` serves the Model Context Protocol over stdio (JSON-RPC 2.0, protocol 2025-06-18, no third-party package). Tools: `list_tasks`, `execute`, `verify`, `read_result`. Limits: only the allowlisted tasks, run ids `[a-z0-9-]{1,40}`, a run budget (`budget_exhausted` after it), results truncated to `--max-chars`, all files under WORKSPACE, every protocol line appended to `WORKSPACE/mcp-log.jsonl`. It makes no network or model calls. `mechforge.agent_loop` is a scripted client used to test it (evidence/e040-agent-adapter). A run driven by a language model has not been done: no local agent or API key is authorized.
