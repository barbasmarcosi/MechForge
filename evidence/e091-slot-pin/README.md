# E091 — Typed yoke slot and crank pin

A centered yoke can declare `assembly_clearance.slot_pins`. The machine
identifies the directed point-on-line joint, re-imports the slot and measures
its four interior faces. It places the crank pin across the yoke thickness.
The guide and crank retain their prior declared axial placement.

The nominal transverse offset of the pin follows the centered yoke crank
radius. The slot gate checks side gap, the end gap throughout that travel
and engagement after the declared allowance. An intended contact exemption
is confined to the owning crank and a yoke whose slot check qualifies.
Unrelated parts still use the whole-assembly clearance check. Detailed
dynamics adds the measured pin mass and inertia to the crank and reruns
Chrono and the support checks.

| Configuration | Side gap bound | End gap bound | Outcome |
|---|---:|---:|---|
| Inclined guide at 0.4 rad | 44.99 µm | 1.045 mm | Verified |
| Guide inclined at −0.35 rad | 44.99 µm | 1.045 mm | Verified |
| Enlarged pin | −65.01 µm | 0.935 mm | Failed with 0.209 mm³ initial overlap |

The fixture uses declared synthetic tolerance and motion bounds. Mounting and
retention capacity, pressure on the slot faces and fatigue remain open.
The enlarged pin prevents the detailed-replay stage from starting.

[Results](summary.json) · [Inclined](inclined.zip) · [Reverse angle](reversed.zip) ·
[Interference](interference.zip)
