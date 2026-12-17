# E092 — Bounded selection after mandatory physical checks

A typed machine can declare `max_complete_candidates` to attempt up to eight
mass-ranked synthesis finalists. Each attempt runs Chrono, packaging and the
same required checks in an isolated artifact bundle. A physical failure
allows the next finalist to run. The first candidate passing every required
check becomes the selected machine. A missing backend stops the search.

| Declared budget | First attempt | Second attempt | Result |
|---|---|---|---|
| Two candidates | 26 mm rod. Guide reaches 0.948 N against a 0.500 N cap. | 80 mm rod. Guide reaches 0.257 N and all required checks pass. | Verified |
| One candidate | Same guide reaction rejection. | Outside the declared attempt budget. | Budget exhausted |

The successful report links the package, CAD and evidence of the second
candidate. The rejected report carries the failed bundle for diagnosis
and leaves the winner empty. The 72- and 33-artifact archives retain the
individual checks and failure reasons. The force cap is synthetic.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-complete-search-recovery.json --out build/e092-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e092-replay
```

[Attempt records](summary.json) · [Recovery](recovery.zip) · [Budget exhaustion](exhausted.zip)
