# E030: Chrono substep self-convergence policy

Status: EXECUTED. All 6 cases pass the unchanged E017 tolerances, including the 4 new held-out cases.

## Why

In E017 the held-out loaded four-bar failed at the fixed 100 HHT substeps per 1 ms sample (motor
work 1.14e-6 J and energy residual 2.43e-6 J against 1e-6 J). The E017 substep study showed
second-order convergence. E017 stays recorded as failed; this experiment does not rewrite it.

## Policy (declared in code before the held-out cases ran)

`substep_policy = {kind: self_convergence, safety: 0.5, max_substeps: 400}`, an optional forward-mode
field of `chrono_dynamics`. Starting from the declared substeps (100), Chrono runs at s and 2s. The
Richardson estimate |x(2s) − x(s)|/3 (second-order method) is computed for position, angle,
velocity, angular velocity and motor work, together with Chrono's own energy balance of the 2s run.
If every value is at most 0.5 × its tolerance, the 2s run is compared with the native reference;
otherwise the substeps double, up to 400. The native reference never enters the choice. Tolerances
are the E017 rule, unchanged.

Order of commits: 0859267 declares the policy and cases. Running then stopped on input validation:
`heldout2_forward_heavy_rocker_fourbar` was declared with 300 steps, and the native reference rejects
300 × refinement 10 (cap 2000). Commit 0cceb85 changed it to 200 steps before it had run; the output folder
was deleted and all six cases rerun. No result was read before that rerun.

## Results

| case | split | substeps chosen | work error J | energy residual J | angle error rad | status |
|---|---|---|---|---|---|---|
| dev_forward_fourbar | development | 200 | 2.30e-9 | 2.31e-9 | 4.88e-9 | passed |
| dev_forward_loaded_fourbar (former E017 held-out) | development | 400 | 7.04e-8 | 1.51e-7 | 1.70e-7 | passed |
| heldout2_forward_loaded_fourbar_fast | held out | 200 | 1.63e-7 | 1.90e-7 | 1.97e-7 | passed |
| heldout2_forward_heavy_rocker_fourbar | held out | 200 | 7.00e-8 | 1.13e-7 | 1.54e-7 | passed |
| heldout2_forward_geared_yoke_braking | held out | 200 | 2.66e-9 | 2.72e-9 | 1.04e-8 | passed |
| heldout2_forward_slider_crank_fast | held out | 200 | 1.29e-8 | 1.33e-8 | 2.59e-8 | passed |

The former failure needed 400 substeps: at 200 its energy balance (6.07e-7 J) was above half the
tolerance, so the policy doubled again. The policy always compares at least 2 × the start value,
so the held-out cases were never compared at 100 substeps; this experiment does not show whether
they would have passed there.

## The estimate is not a bound

On five cases the Chrono-only estimate matches the measured error against the native reference
within 20%. On `heldout2_forward_heavy_rocker_fourbar` it underestimates it: angle estimate 3.6e-8
against 1.5e-7 measured, work 5.6e-9 against 7.0e-8. The 100 and 200 substep runs differ little, so most of
the remaining difference is probably not HHT substep error. Other candidates, not tested here: the
native RK4 reference at refinement 10, or the 1e-12 kg m² shaft inertia Chrono adds. The case still passes, but the policy
must not be read as guaranteeing the tolerance.

## Files

`runs/<case>/` (request, result, manifest; `python -m mechforge.run verify` reports all six valid),
`run-summary.json`. Code: `mechforge/chrono_dynamics.py` (`_check_policy`, `_self_estimate`,
`_self_convergence`), `mechforge/chrono_examples.py` (`POLICY`, `convergence_cases`).
Tests: `tests/test_chrono.py` (`SubstepPolicy`, `PolicyWithChrono`).

    MECHFORGE_ENV_ROOT=... python -m mechforge.chrono_examples run OUT e030
