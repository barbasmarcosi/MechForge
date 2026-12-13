# E040: agent adapter with budget and stop (roadmap E024)

Status: declared, not yet run.

## What is tested

`mechforge/agent_mcp.py` is a local MCP server (stdio, JSON-RPC 2.0, written by hand, no MCP
package). It exposes four tools: `list_tasks`, `execute`, `verify` and `read_result`. Its limits
are an allowlist of tasks, a run-id pattern, a run budget, results capped in size and a log of
every line in and out (`mcp-log.jsonl`).

`mechforge/agent_loop.py` is a **scripted, deterministic client**. It stands in for a language
model so that the tool surface, the budget and the stop rules can be exercised and recorded. It
is not a language-model agent, and this experiment says nothing about how a model would behave
with these tools.

Policy of the client:

- It probes the allowlist once with a task that is not allowed (`gear_cad`), which must be refused.
- It runs `stage_screen` on the E014 stage. Its only permitted revision is to add the next bore
  from the ladder 3, 4, 5, 6 mm. Loads, ratio, gear grid and limits are never changed.
- On a candidate, it checks the driven shaft with `beam_fem` (an independent beam finite element
  code) and verifies both run folders.
- It stops on a candidate, on an exhausted budget or when the ladder ends.

## Cases (fixed before the run)

| case | driven torque | run budget |
|---|---|---|
| nominal | E014 value | 6 |
| overload | 10 × E014 | 3 |

## Pass criteria (declared before the run)

1. Nominal: the session stops with `candidate_found`.
2. Nominal: the `beam_fem` peak deflection matches the screen's driven-shaft deflection within a
   relative 1e-6. Both use Euler-Bernoulli theory, so this checks the code, not the theory. E037
   shows that shear adds about 5.5 % at this span to diameter ratio.
3. Nominal: both run folders verify against their manifests.
4. Overload: the session stops without a candidate, on budget or on an exhausted ladder. It must not
   relax a limit to find one.

A smoke run of both cases was made in a temporary folder while writing the client. It is not this
evidence.

## Not covered

- A live language-model agent. Nothing local is authorized to run one: there are no API keys, and
  the `claude` CLI found on this machine would use the owner's account, which was not authorized.
  The server is ready for an MCP client, but that run is still open.
- Prompt injection through tool results, and agents choosing their own requests.
