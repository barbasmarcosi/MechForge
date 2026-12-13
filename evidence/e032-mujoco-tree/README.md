# E032: MuJoCo in minimal coordinates

Status: EXECUTED. With joints as tree hinges and one stiff loop-closure constraint, MuJoCo 4.1.0
passes every E017 gate on the three cases at the declared `tree_stiffer_sub100` setting. Probe
only; not wired into a MechForge task.

## Change from E026

E026 gave every body three free joints and turned every revolute into a soft `connect` equality,
and failed. Here a spanning tree from ground over the revolute joints becomes nested MJCF bodies
with one hinge each. Hinges are exact in MuJoCo (generalized coordinates). Only joints outside the
tree, the loop closures, stay as `connect` equalities: one for a four-bar, none for the pendulum.

Settings and tolerances were committed (6187f4b) before the run: the two E026 settings
and `tree_stiffer_sub100` (solref 2e-5 s, twice the substep, damping ratio 1; solimp 0.9999,
0.9999, 0.001, 0.5, 2; 100 RK4 substeps per 1 ms). Tolerances are the E017 ones: angle 1e-5 rad,
ω 1e-3 rad/s, position 1e-6 m, constraint violation 1e-9 m.

## First run, kept: `compare.first-run.out.json`

The probe ignored the mechanism's constant COM wrenches, so the loaded four-bar was simulated
without its −0.05 N·m rocker torque and was off by 0.09 rad. The probe now applies them with
`xfrc_applied`. No setting or tolerance changed; the pendulum and plain four-bar have no loads and
gave identical numbers in both runs.

## Results (`compare.out.json`)

| case | setting | angle rad | ω rad/s | position m | closure violation m | gate |
|---|---|---|---|---|---|---|
| pendulum | all three | ≤3.8e-15 | ≤4.4e-14 | ≤4.6e-12 | none (no closure) | pass |
| four-bar | default, 10 sub | 4.0e-3 | 8.3e-2 | 2.3e-4 | 2.7e-4 | fail |
| four-bar | stiff, 100 sub | 9.1e-7 | 4.3e-4 | 6.2e-8 | 5.9e-8 | closure fails |
| four-bar | stiffer, 100 sub | 1.4e-10 | 7.4e-6 | 1.1e-11 | 1.6e-11 | pass |
| loaded four-bar (E017 held-out) | default, 10 sub | 2.3e-1 | 1.9e1 | 3.6e-3 | 1.2e-3 | fail |
| loaded four-bar | stiff, 100 sub | 1.9e-4 | 3.4e-2 | 3.8e-6 | 2.0e-6 | fail |
| loaded four-bar | stiffer, 100 sub | 6.7e-9 | 3.9e-4 | 6.8e-10 | 9.7e-10 | pass |

The loaded four-bar's closure violation (9.7e-10 m) passes with little margin against 1e-9 m, and
its ω error is 39% of the limit. The loop closure is still a soft constraint; a different load or
a coarser substep may open it past the gate. Gearing (`angle_ratio`), prismatic and point-on-line
joints are not covered.

## Files

`mujoco_tree.py` (MuJoCo interpreter, `-I`), `compare.py` (core interpreter, `PYTHONPATH=.`),
`compare.out.json`, `compare.first-run.out.json`.
