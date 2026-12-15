# E075 — Bore-size budget after the nominal assembly check

The calculation pins the accepted E073 shaft and the verified nominal E028 gear sweep from
the same transmission. It checks the archived gear centers and phase and uses the sweep's
**9.071804 µm** lower bound for clearance under that model.

Rigid insertion through the lower bearing journal sets the bore minimum to the journal upper
size plus any required diametral insertion margin. The worst radial shift on the gear seat is
half the difference between the largest bore and the smallest shaft seat. The calculation
subtracts that shift and the declared radial error from the nominal sweep bound and keeps
the remainder strictly above the requested clearance reserve.

| Scenario | Minimum bore | Exclusive maximum bore | Width |
|---|---:|---:|---:|
| Ideal geometry with zero reserve | 5.009000 mm | 5.010144 mm | 1.144 µm |
| 2 µm additional diametral entry margin | 5.011000 mm | 5.010144 mm | Empty |
| 1 µm additional radial error | 5.009000 mm | 5.008144 mm | Empty |

The extra margins are declared sensitivity cases. The width quantifies the clearance that can
be guaranteed by the given model. Empty scenarios do not establish an actual collision.
Bearing bore tolerances, shaft compliance, temperature, retention and installation tooling
remain outside the calculation. The modeled Ø5.000 mm bore still has −9 µm diametral margin
at the journal's upper size.

```powershell
build/cad/Scripts/python.exe -m mechforge.run execute examples/gear-bore-budget.json --out build/fit-budget-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/fit-budget-replay
```

[Input](run/request.json) · [Calculated intervals](run/result.json) · [Manifest](run/manifest.json)
