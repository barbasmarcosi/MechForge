# E031: diagnosis of FCL continuous collision (CCD) on rotating meshes

Status: EXECUTED, diagnosis only. FCL's CCD stays unused in MechForge. Decisions keep using the
E022 certified sweep (FCL distance and discrete collision, which agree with OpenCASCADE).

Tool: python-fcl 0.7.0.11 (bundles FCL 0.7.0), `cad` profile. Solver: conservative advancement,
the only FCL solver that handled rotation in E022.

## Finding

FCL's conservative advancement on triangle meshes gives answers that depend on where the scene
sits in the world frame, not only on the relative motion. Translating the whole scene, which
changes nothing physical, changes the answer:

Gear pair (E022 designed backlash, nominal centre, one tooth pitch in 12 segments; `probe2.py`):

| scene shifted in x by | clear segments reported colliding (should be 0) | real contact (gear b 1% slow) |
|---|---|---|
| −13.5 mm (gear b axis at the origin) | 0 | missed |
| −6.75 mm | 1 | missed |
| 0 (gear a axis at the origin, as in E022) | 12 | found 0.029 rad early |
| +10 mm | 0 | missed |
| +100 mm | 0 | missed |

The real contact reference is the first pose where FCL's discrete collision reports contact,
found by bisection to 1e-9 rad (θa = 0.46045 rad).

Sphere on a 5 mm orbit passing a fixed sphere (closed-form contact 0.64448 rad; `probe3.py`):

| moving sphere's axis | fixed sphere written as | screw motion | linear motion |
|---|---|---|---|
| through the origin | vertices in place, identity transform | 0.64437 rad (correct) | missed |
| through the origin | vertices at origin, translated transform | missed | missed |
| at x = 10 mm | either | missed | missed |

So the E022 sphere check passed only because that scene happened to have the rotation axis through
the world origin and the fixed body with an identity transform. Two gears turn about different
axes, so no placement puts both in that form.

What does not change the answer: `num_max_iterations` (100 or 10000) and the argument order of the
moving and fixed body (`probe.py`, `probe2.py`). E022 already showed the answer does not change
with model scale or with the time-of-contact tolerance.

## Conclusion

FCL 0.7 CCD with rotating meshes is not usable here: it reports collisions that do not happen
and misses ones that do, depending on scene placement. I did not find or file an upstream
report, and I did not test newer FCL builds (python-fcl 0.7.0.11 is the newest wheel checked
in E022). The problem is recorded as BLOCKED upstream, not worked around.

## Files

`probe_lib.py` (helpers; reuses the E022 worker's tessellation), `probe.py`, `probe2.py`,
`probe3.py` and their `.out.json` outputs. Run each with the `cad` interpreter and `-I`.
