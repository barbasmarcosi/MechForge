# E009: multi-case graph search

Given a bounded library of graph templates, choose a topology and parameters satisfying all specified operating cases. The same planar solver handles every topology. Each template contains an explicit parameter grid, mechanism graph, and output body/axis. Numeric fields may be replaced with {"$param":"radius_m","scale":0.5,"offset":0}; no code execution. All lengths SI. Each case supplies rpm, constant COM loads and min/max bounds on stroke, peak speed, peak acceleration, peak input torque and moving mass. Maximum 32 candidates, four cases, 72–360 initial samples; selected candidates refined at twice resolution. Every candidate reports metrics or failure reason. Ranking: moving mass then worst peak torque. No candidate is not a global impossibility proof.

```python
from mechforge.graph_search import search
from mechforge.graph_search_examples import requirements
result = search(requirements(True))
```

For CLI: generate the spec as JSON from requirements(True), then python -m mechforge.graph_search spec.json --output result.json.

## Local observations

Both cases require 39–41 mm stroke: nominal 60 rpm/10 N, loaded 90 rpm/15 N. Six candidates per request (direct or ideal -2 angular ratio, radii 15/20/25 mm). Normal min peak speed 0.1 m/s: direct wins, 2 coarse passes; high min peak speed 0.2 m/s: geared wins, 1 coarse pass. Both winners use radius 20 mm. Normal loaded speed 0.18849555921538758 m/s, peak torque 0.30008325425598076 N*m, mass 0.15 kg. Fast loaded speed 0.37699111843077515 m/s, peak torque 0.6039328208597463 N*m, mass 0.19 kg. Reducing loaded torque maximum to 0.4 N*m in the fast request yields no winner. Three new graph-search tests, combined nine E008/E009 tests passed locally in 4.897 s.

## Limitations

Templates and all masses/inertias are provided, not derived from CAD; illustrative fixed mass/inertia even when radius varies. Kinematic transmission is ideal, not designed gears. Sampled maxima, explicit cases not uncertainty distributions, only projected COM motion, one DOF, no contact, tolerances, structural or external validation. No topology invention. Existing solvers and CLI unaffected.
