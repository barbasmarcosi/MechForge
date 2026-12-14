# Nominal axial installation

Outcome `nominal_sequence_verified`

Both shafts are positioned on the archived axes before installing the mobile parts.

| Step | Part | Axial entry |
|---|---|---|
| 1 | `driver_gear` | lower |
| 2 | `driven_gear` | lower |
| 3 | `driver_upper` | upper |
| 4 | `driven_upper_spacer` | upper |
| 5 | `driven_lower_spacer` | lower |
| 6 | `driven_upper` | upper |
| 7 | `driven_lower` | lower |
| 8 | `driver_lower` | lower |

1 pair check blocks the declared trial order.

The largest measured trial obstruction is 62.2484 mm³ between `driven_lower` and `driver_lower`. [STEP witness](obstruction.step)

17 shaft checks passed.

## Scope

- Rigid, coaxial translation only, with the two gear phases fixed at the archived pose.
- The overlap bounds apply to nominal CAD solids. Bore tolerances, retainers, housing, tools and handling space require separate evidence.
- An intersecting envelope without an exact collision witness remains unresolved.
