# E084 — Bounded redesign of materialized support placement

The required `support_layout` gate accepts a fixed placement or a declared
axial grid. Search input supplies `offset_options_z_m` for each support body,
`min_gap_m`, a `max_candidates` budget and the `min_axial_span` objective.
The runner checks the Cartesian product against its budget before creating
any layout. It imports the verified support parts once and evaluates the
same clearance gates for every placement. The selected placement minimizes
the occupied axial span among verified candidates in the declared grid.
Ties use trial order.

| Configuration | Axial offset of guide | Axial span | Smallest continuous gap bound | Status |
|---|---:|---:|---:|---|
| Slider | 0 mm | 28 mm | 0 mm | Failed with 124.350 mm³ initial overlap |
| Slider | 16 mm | 33 mm | 0 mm | Pending. Initial pose clear; full-travel enclosure inconclusive |
| Slider | 20 mm | 37 mm | 3.99999 mm | Selected |
| Yoke | 24 mm | 41 mm | 7.99999 mm | Verified |
| Yoke | 20 mm | 37 mm | 3.99999 mm | Selected |
| Yoke | 0 mm | 28 mm | 0 mm | Failed with 2,472.984 mm³ peak pair overlap |

All six layouts use the same mandatory 1 mm minimum gap. The archived
result retains the assembled STEP and exact status of every trial,
including the unresolved enclosure. Both machine runs passed with a
verified placement. The tests cover budget exhaustion and the distinction
between initial clearance and an inconclusive continuous bound.
Optimization covers only declared axial offsets and materialized
support solids under nominal motion.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-support-search-slider.json --out build/e084-slider-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e084-slider-replay
```

[All six trials](summary.json) · [Slider archive](slider.zip) · [Yoke archive](yoke.zip)
