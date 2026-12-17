# E090 — Functional synthesis of planar reciprocating outputs

A version-1 typed output can declare `kind: linear_reciprocating`. Stroke,
frequency, load and axis domains are shared across its slider and yoke
converter options. Typed synthesis evaluates their Cartesian product with
transmission choices within the original candidate budget. Results record
the concrete converter even when a candidate fails.

When a machine request prescribes pin joints or rectangular rod FEM,
their directed revolutes and rod identities are passed to typed synthesis.
Candidates that lack the required topology are rejected before dynamics.
The normal Chrono, geometry and downstream checks still apply to the
candidate that is selected.

| Development case | Candidates | Result |
|---|---:|---|
| Free converter choice | 6 | Selected yoke. Both direct converters passed synthesis. The selected package passed guide, support and layout checks. |
| Directed crank-to-rod pin required | 6 | Selected slider. The yoke lacks the required revolute. The selected package passed detailed dynamics and pin strength. |
| Yoke domain with a crank-to-rod pin required | 3 | Infeasible within its declared grid. |

These runs cover planar centered converters under one motor input.
They retain 28, 44 and 6 verified artifacts respectively.

[Candidate summaries](summary.json)
