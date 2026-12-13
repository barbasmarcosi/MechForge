# E022: python-fcl, collisions and a certified clearance sweep

Status: EXECUTED. All 88 method checks pass. 4 of the 6 checks on FCL's own continuous collision
(CCD) fail: on every gear case that is clear, FCL's CCD reports a collision that does not happen.
The run's summary is therefore `checks_failed`, with the failures listed under `fcl_ccd_failed_checks`.

Tool: python-fcl 0.7.0.11 (BSD; wheel bundles FCL 0.7.0, libccd and octomap, all BSD), installed
with `pip install --no-deps` into the `cad` profile (wheel SHA-256
7ae81c84ff19d7dc0cd3c1c7a7966c89ecbe7b3484942d278b5ec563cd5f0247). Its metadata also lists Cython,
which is not needed at run time and was not installed.

Code: `mechforge/collision.py`, `mechforge/workers/fcl_sweep.py`, `mechforge/collision_examples.py`;
tests: `tests/test_collision.py`.

    MECHFORGE_PYTHON_CAD=/home/claude/venvs/cad/bin/python /home/claude/venvs/core/bin/python -m mechforge.collision_examples OUT

## Method

Sampling poses says nothing about the motion between them. The sweep tessellates each STEP
solid with OpenCASCADE (linear deflection 0.5 µm, angular 0.05 rad; reported deflection
0.26 µm per gear), asks FCL for the mesh distance d, and advances the driver by
h = 0.9 (d − δa − δb) / V. V = Ra + Rb·|ratio| bounds how fast any surface point moves per radian
of driver rotation. Over the step the true distance stays above d − δa − δb − V·h > 0. The run
stops when the clearance left falls below a 0.5 µm floor, or at contact.

This certifies the tessellated solids plus OpenCASCADE's own deflection estimate, on rigid fixed
axes with an exact ratio. It is not a proof for the exact B-rep, and it says nothing about shaft
deflection, bearing play or manufacturing error.

## Results

| Case | E018 gap formula | Sweep | Steps | Certified minimum clearance | Minimum mesh distance |
|---|---|---|---|---|---|
| Designed backlash, nominal centre | 17.4 µm | clear | 221 | 9.07 µm | 17.0 µm |
| Designed backlash, centre −20 µm | 10.6 µm | clear | 365 | 5.35 µm | 10.2 µm |
| Designed backlash, centre +20 µm | 24.3 µm | clear | 158 | 12.9 µm | 23.9 µm |
| Designed backlash, centre −60 µm | −3.1 µm | contact | 1 | — | 0 |
| Zero backlash, nominal | −1.4 µm | contact | 1 | — | 0 |
| Zero backlash, centre −20 µm | −8.2 µm | contact | 1 | — | 0 |
| Zero backlash, centre +20 µm | 5.5 µm | clear | 720 | 2.53 µm | 5.12 µm |

Each case sweeps one driver tooth pitch (20°). Cases whose formula gap lies within the 5 µm E018
geometry tolerance of zero (−3.1 µm and −1.4 µm) are recorded and not gated; the contact found
there agrees with the overlap OpenCASCADE measured at the zero-backlash poses. FCL mesh distances at the 72 E018 poses match the
OpenCASCADE B-rep distances within the sum of deflections, and FCL collides at every pose where
OpenCASCADE found common volume.

Orbit validation: a 1 mm sphere on a 5 mm orbit passes a fixed sphere. Both end poses are clear,
3.0 mm and 0.59 mm apart, so end-pose sampling misses the contact. The sweep stops at 0.64416 rad.
The closed-form contact is at 0.64448 rad, and the exact distance at the stop is within the
floor plus two deflections. FCL's CCD puts the contact at 0.64443 rad, which is correct.

## FCL continuous collision

`ccd_probe/` holds two small scripts and their output:
- Translation of a sphere through another: conservative advancement with translation or linear
  motion gives the exact time of contact, 0.3. Screw motion gives 0.03. Ray shooting and the
  polynomial solver report no collision.
- Rotation of a mesh sphere into a fixed one: screw motion with conservative advancement gives
  0.41030 against the exact 0.41029. Linear motion with conservative advancement misses the
  collision entirely.
- On the gear pairs, screw motion with conservative advancement reports collisions in 10 to 12 of
  12 segments on cases the sweep certifies clear by 2.5 to 12.9 µm. That result does not change
  with model scale (mm, m, µm) or with the time-of-contact tolerance.

FCL's CCD is not used for any decision in MechForge. E031 (`evidence/e031-fcl-ccd`) traces the failure to FCL's CCD depending on where the scene sits in the world frame. Only FCL's distance and discrete collision
queries are used, and both agree with OpenCASCADE on the E018 poses.

## Inputs

`run/inputs/` holds copies of the two E018 run folders' request, result and STEP files, so the
run can be checked without the E018 folders. `python -m mechforge.run verify evidence/e022-fcl/run`
reports no missing or modified files.
