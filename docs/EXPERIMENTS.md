# Local experiment evidence
E001: 180 candidates, 170 feasible oscillating designs, 9 accepted. Best ground/crank/coupler/rocker = 100/25/110/55 mm; sampled sweep 60.032449544242795 deg, minimum transmission 38.26785485822296 deg. Initial results are reproducible using the example input.

E002: CadQuery 2.8.0. Local command: python -m unittest discover -s tests -v. Observed 7 tests passed in 2.671 s (including four STEP roundtrips at 0, 90, 180, 270 deg). Each roundtrip verified link lengths, hole centers and axes, analytical volume and imported solid validity; compound contains four solids and matches summed volume. Explicit example: python -m mechforge.cad result.json build/cad --theta 90.

The CAD parameters (width 16 mm, thickness 5 mm, holes 6 mm, layer gap 1 mm) are illustrative choices, not derived from load requirements. No pins or physically validated joints. No dynamics, FEM, manufacturing or agent execution. STEP files generated locally, not committed as large generated artifacts; reproduce with CLI. Raw example report in examples/cad-report.json.

E001 independent geometric sweep cross-check: python -m mechforge.verify examples/fourbar.json. Closed-form rocker extrema using collinearity, checked 170 strict crank-rocker designs, excluded 10, accepted 9; no acceptance disagreement in this grid. Maximum sampled sweep deviation 0.0035896513082747106 deg; exact best sweep 60.03284436631782 deg. 10 tests passed locally in 3.024 s. The independent sweep formula does not replace the sampled synthesis acceptance yet. See examples/verification-report.json.
