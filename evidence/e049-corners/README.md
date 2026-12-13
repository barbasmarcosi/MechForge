# E049 — sensitivity to specified perturbations, 2026-12-13

Development protocol. Hypothesis: the E048 boundary design loses feasibility
under small perturbations. Compare its exact stored length, a 45 mm alternative
and the E046 grid winner (80 mm). Enumerate all eight corners independently
per design. Use ±0.1 mm rod length, ±1% pin diameter and ±1% applied load.
These are assumed sensitivity ranges, with no distribution, tolerance class
or material rating implied. Keep the E046 thresholds, 240 samples per output
cycle and E048 free-body pressure maximization over 3840 phases plus local
search. Require every corner to pass both checks. Rank survivors by worst
moving mass. Retain all rejected trials. Corner feasibility does not establish
interior bounds or robustness to unmodeled effects.
