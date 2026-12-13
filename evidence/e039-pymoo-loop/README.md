# E039: pymoo inside the stage design search

E024 checked pymoo on a table that MechForge had filled in before the run. E039 puts NSGA-II in
the loop: `mechforge/moo.py` (task `stage_moo`) starts `workers/pymoo_loop.py` in the optimization
profile, and for each population pymoo proposes, MechForge evaluates the points with the native
stage screen (gear pair plus both shafts) only when asked. The channel is new
(`backends.run_worker_loop`, one JSON object per line); the worker still imports nothing from
MechForge.

Request (`mechforge/moo_examples.py`, pushed in commit 747c9cc before the run): 10 gear modules x 72
driven tooth counts x 19 common bores = 13 680 points (E024: 4 160), seeds 11 to 15 (E024: 1 to 5),
population 40, 40 generations, and the E024 limit: each seed's front feasible and at least 0.99 of
the exact front's normalised hypervolume. Objectives: centre distance and the larger shaft von
Mises stress, both minimised. The full grid is also enumerated natively to score the fronts.

## Result (`run/`, verifies valid): 4 of 5 seeds pass; seed 14 fails

| seed | points asked | distinct points evaluated | front points | on the exact front | hypervolume ratio |
|---|---|---|---|---|---|
| 11 | 1600 | 1238 | 40 | 28 | 0.9912 |
| 12 | 1600 | 1248 | 40 | 24 | 0.9950 |
| 13 | 1600 | 1231 | 40 | 33 | 0.9964 |
| 14 | 1600 | 1128 | 40 | 29 | **0.9876** (limit 0.99) |
| 15 | 1600 | 1269 | 40 | 30 | 0.9914 |

The grid has 4 983 feasible points and an exact front of 188 points. All returned points are
feasible. Each seed evaluated about 9 % of the grid; the five seeds together needed 3 911 distinct
native evaluations (29 %). The pymoo process, including the native evaluations it waited on, took
6.5 s.

Why seed 14 falls short: NSGA-II returns at most one population (40 points), while the exact front
has 188, so every front is a sample of it and the hypervolume ratio depends on how evenly those 40
points spread. A larger population would probably pass, but changing it after seeing this result
would make the run development, not a held-out check, so this run stays as it is.

## What this does and does not show

The loop works: pymoo drives the search and MechForge evaluates on demand. One native stage
evaluation takes about 1.2 ms here (timed on 20 points, not on the whole run), so enumerating this
grid costs roughly 16 s and pymoo is not needed for it; the point is the
mechanism, for spaces too large to enumerate. There, nothing would check the front, and that has to
be said with any result. Objectives are the stage screen's nominal values, no tooth strength,
fatigue or catalogue data.
