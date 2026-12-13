# E029: closing two E028 failures (bearing STEP, rotor reference)

## Bearing 625 STEP

Cause, found by reading cq_warehouse 0.8.0 `Bearing.make_bearing`: the rings are plain rectangular
sections revolved, and the twelve 2.25 mm balls sit in a 1.8 mm radial gap, so each ball overlaps both
rings. cq_warehouse fuses everything into one solid whose single shell joins rings and balls along those
overlaps; OpenCASCADE accepts it in memory but the STEP re-import is invalid and 7.7 % too large.

Workaround in `mechforge/workers/cq_components.py` (`bearing_solids: "separate"` in the `components`
spec; the default stays `fused`, cq_warehouse as built): build the same rings and balls from
cq_warehouse's own `outer_race_section`, `inner_race_section` and `roller`, cut the balls out of the
rings, and export 14 separate solids. Their union is cq_warehouse's fused shape.

| run | STEP re-import | volume vs in-memory | solids valid after re-import | status |
|---|---|---|---|---|
| `hardware_fused` (as built) | 1 solid | +7.72 % | no | checks_failed (kept) |
| `hardware_separate` | 14 solids | 1.4e-12 | yes | checks_passed |

Separate parts against cq_warehouse's fused volume: 2.3e-8 relative (limit 1e-6, set after the first
measurement as a boolean-cut tolerance). build123d 0.14.0 on OCP 8 rereads the separate file as 14 valid
solids, 681.290 mm³ (`build123d_reread.out.json`); the fused file stays invalid there too. Pint audit of
both runs passes (`units.json`).

Limit: the cut leaves grooves of exactly ball radius. That is a CAD proxy for display, mass and
clearance, not a raceway profile; no catalogue geometry or rating is claimed.

## Rotor reference for short shafts

E028's rotor gates compared ROSS (Timoshenko element with shear, rotary inertia and gyroscopics) with a
native Euler-Bernoulli model. `mechforge/rotor_modal.py` now also has a native Timoshenko FE
(Friedman-Kosmatka element, Cowper shear coefficient as ROSS's default) and a forward synchronous
whirl solve (shaft rotary inertia counted as -rho*I, disk Id - Ip). The native element is checked against
the exact simply supported Timoshenko beam in `tests/test_rotor_modal.py`: within 1.3e-5 (mode 1) and
1.9e-4 (mode 2), at rest and in forward whirl.

`evidence/e028-transmission/run2` reruns the pipeline with these checks (same tolerances as E020:
1 %, 2 %, 0.5 %) and the separate bearing: every step passes. ROSS matches the native Timoshenko model to
1e-12 at rest and 1.6e-9 for the forward critical speed. That near-identity is expected, since both use
the same element and mesh: it shows ROSS is assembled and solved as described, while the exact-beam test
is what checks the element itself. It also explains E028's diagnostic: the 2.6 % left on mode 2 with
shear off was the shaft's rotary inertia, which the Euler-Bernoulli reference does not include.
