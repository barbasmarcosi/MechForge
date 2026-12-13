# E038: long startup from several crank phases and periodic speed check

E012/E019 left the startup gate covering one start phase and 0.12 s, short of steady running.
E038 adds `actuation.periodic`, an opt-in step of `physical_screen` (`'periodic'` in the spec):

- the driver is started at rest from each of four driver angles (0, 90, 180, 270 degrees) and run for
  4 s with 1 ms RK4 steps, in four chained segments of 1000 steps (each segment starts from the
  previous end state; `forward.simulate` can now start at another angle or pose);
- over the last two complete driver revolutions: speed within 25 % of target (the startup
  example's own tolerance), change at the same angle from one revolution to the next at most 1 % of
  target, spread of the last-revolution mean speed across phases at most 1 %, energy residual at most
  1e-3 J per segment, and the first phase rerun with 0.5 ms steps within 1 % on mean speed.

The gates were fixed in `physical_examples.periodic_example()` and pushed (commit 3d8e394) before
the run. While writing the code only phase 0 over 3 s had been looked at.

## Result (`run/`, verifies valid)

The physical example's winner (slider-crank, one -2 stage, large illustrative motor, loaded case,
90 rpm target) passes all gates.

| quantity | value | limit |
|---|---|---|
| complete driver revolutions in 4 s | 5 | at least 2 |
| last-revolution speed band | 69.9 to 110.1 rpm | 67.5 to 112.5 rpm |
| largest speed error in the last revolution | 22.4 % | 25 % |
| last-revolution mean speed | 87.89 rpm | (reported) |
| change from one revolution to the next | 1.7e-5 of target | 1e-2 |
| spread of mean speed across phases | 2.7e-7 of target | 1e-2 |
| 1 ms vs 0.5 ms mean speed | 2.9e-7 of target | 1e-2 |
| energy residual, first segment / later segments | 5.6e-4 J / 8e-9 J | 1e-3 J |

What it shows: the speed settles within the first second and repeats from one revolution to the next.
The mean speed is 2.3 % below target, the offset to expect from a proportional speed controller
under load, and the speed swings about ±22 % within each revolution, close to the 25 % limit. Phases
0 and 180 (and 90 and 270) give identical results because the crank makes two cycles per driver
revolution through the -2 stage, so the dynamics repeat every half driver turn.

## Limits

Native fixed-step RK4 on the one-DOF rigid model; no external solver checked this trajectory (E017
and E030 cross-check the same integrator family against PyChrono on other mechanisms). Illustrative
motor envelope and proportional controller, no electrical or thermal model, no friction except what
the model carries. The speed checks sample the trajectory; they are not continuous bounds.
