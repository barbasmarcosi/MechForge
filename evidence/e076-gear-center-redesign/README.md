# E076 — Center-distance comparison for the driven gear bore

The run compares the three distances with archived E028 gear sweeps, at their verified
phases. It keeps the E073 shaft dimensions and tests an additional **2 µm diametral entry
margin** and **1 µm relative radial error** together. The lower bore limit is inclusive and
the upper limit is exclusive. Values in the table are rounded. Use the JSON for exact bounds.

| Center distance | Archived clearance lower bound | Minimum bore | Exclusive maximum bore | Result |
|---:|---:|---:|---:|---|
| 13.480 mm | 5.352 µm | 5.011000 mm | 5.000705 mm | Empty |
| 13.500 mm | 9.072 µm | 5.011000 mm | 5.008144 mm | Empty |
| 13.520 mm | 12.852 µm | 5.011000 mm | 5.015704 mm | 4.704 µm wide |

At 13.520 mm the ideal involute mesh has a transverse contact ratio of 1.572 and a
tangential force of 105.404 N under the original factored torque. The original limits
are 1.3 minimum and 200 N maximum. The candidate also passes the original center-distance,
minimum-rim, nominal shaft-stress and peak shaft-deflection checks. The analytical
driver and driven peak deflections are 9.765 and 9.823 µm. The bore scenario's 1 µm
radial allowance is an input and leaves the actual load-dependent gear position unresolved.
[KG Gear technical data](https://www.kggear.co.jp/en/wp-content/themes/bizvektor-global-edition/pdf/TechnicalData_KGSTOCKGEARS.pdf#page=35)
· [SDP/SI involute gearing reference](https://www.sdp-si.com/resources/elements-of-metric-gear-technology/page2.php)

Translating the driven solids 0.020 mm and re-importing the adjusted STEP restored
all 62 solids. The verified axial order passes the 28 moving-part pair checks with
zero reported overlap bound. The STEP represents the archived gear bore geometry.
The calculated bore range leaves production dimensions, torque retention and loaded
or physical assembly validation open.

```powershell
build/cad/Scripts/python.exe -m mechforge.run execute examples/gear-center-redesign.json --out build/gear-center-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/gear-center-replay
```

[Full run and manifest](run.zip) · [All candidate results](result.json) ·
[Installation result](installation-result.json) · [Adjusted nominal STEP](adjusted_assembly.step)
