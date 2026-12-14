# E069 — Redesign after an independent comparison fails

This development stress test uses the E066 inputs with a tighter acceleration comparison of
0.001 m/s² and a two-candidate verification budget. It applies that bound once, before running
either candidate. The E066 baseline and its original tolerances remain archived.

| Rank | Converter | Nominal error, m/s² | Loaded error, m/s² | Outcome |
|---|---|---:|---:|---|
| 1 | Slider-crank | 0.0008311 | 0.0018743 | Loaded comparison fails |
| 2 | Scotch yoke | 0.0005525 | 0.0012448 | Loaded comparison fails |

Chrono runs both load cases on both candidates. The runner preserves the failed comparisons
and returns `failed`. The top-ranked design remains a proposal. A focused workflow test injects
a first comparison failure and a second comparison pass, and checks that the final BOM uses
the selected alternative while the declared tolerances stay fixed.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE\mamba"
build/cad/Scripts/python.exe -m mechforge.run execute evidence/e069-independent-redesign/request.json --out build/redesign-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/redesign-replay
```

The [summary](summary.json) and [complete run](run.zip) include the variant identities, source
and artifact hashes, rejected designs, and full native and independent solver data.
