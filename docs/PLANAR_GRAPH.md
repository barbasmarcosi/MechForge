# E008: planar graph v1

The solver assembles position constraints C(q,theta)=0 from rigid-body incidence. Each moving body has planar COM coordinates (x,y,angle); ground is fixed at the origin. Lengths and translations in metres, angles in radians, masses kg, polar COM inertia kg*m^2. Gravity and constant world-frame COM wrenches are explicit. All geometry and inertial properties in examples are illustrative, not manufacturing specifications.

Joint kinds: revolute (two anchor coincidences); prismatic (point on moving line and fixed relative angle); point_on_line (one normal constraint); angle_ratio (unwrapped b.angle = ratio*a.angle + offset_rad). Anchors and axes are in the corresponding body frame. Axis must be unit length. Angular ratio is an ideal kinematic constraint, not gear geometry or an automatically designed transmission.

One absolute body-angle driver; nominal constraint count must leave exactly one DOF. Initial poses must already satisfy constraints. Newton continuation, scaled Jacobian condition check, analytic first and second derivatives, inverse dynamics via J^T multipliers. Constant positive input speed and closure after exactly one revolution required. Nonperiodic and fractional-ratio graphs may therefore be rejected even if physically feasible over longer horizons. No detection of every possible singularity between samples. Constraint multiplier units depend on constraint row: translation N, angular N*m. No actual pin forces certified.

Usage:
```python
import json
from mechforge.planar import search
result = search(json.load(open("examples/planar-geared-yoke.json")))
```

Four independent example configurations at 60 rpm, 360 intervals + endpoint each (1444 states). See examples/planar-summary.json. Geometric/derivative comparisons in tests/test_planar.py; torque cross-check via energy difference. All six new tests passed locally. Full repository regression suite not rerun in this environment because the current checkout could not be cloned; only new files and tests were executed. The existing specialized solvers remain unchanged.

No contact, collisions, deformable bodies, forward dynamics, arbitrary DOF count, gear teeth, tolerance, physical or external solver validation. No universal synthesis claim: a supplied graph is solved, not invented from a natural language requirement. Next: graph-based parametric synthesis and generic output metrics, multi-load case robustness, assembly/CAD mapping, external validation.
