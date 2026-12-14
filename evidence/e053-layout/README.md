# E053 — axial packaging of the E028 stage, 2026-12-13

Use the original E028 run2 stage, gear and separate bearing runs, nominal
gear spacing and first mesh pose. Compare the two layouts in
examples/axial-stage.json. All offsets are measured from the gear midplane
to the midpoint of the pair of bearing centres. Keep the original spans.
The coplanar bearings should intersect, the staggered pairs should have
1 mm axial separation. Require all pairwise component common volumes at
most 1e-6 mm³, including nominal line-to-line fits. Re-evaluate both shaft
screens at the new load positions with original limits. Require valid
reimported solids, identical count, total volume within 1e-6 relative and
individual solid centroids within 1e-5 mm after STEP exchange. Preserve
negative results. Assumed shaft density, extension and offsets are development
inputs. One static pose. No linkage, retention, housing or load-transfer
features. Nominal fits transmit no modeled torque.

## Results, run of 2026-12-13

Command, from the repository root with the cad profile:

```powershell
build/cad/Scripts/python.exe -m mechforge.axial_stage evidence/e028-transmission/run2 examples/axial-stage.json evidence/e053-layout
```

Sources are the verified E028 run2 manifests (`1_stage`, `2_gears`, `3_hardware`); the
report pins their manifest hashes and the SHA-256 of `axial_stage.py` and `shaft.py`.
CadQuery 2.8.0, cadquery-ocp 7.9.3.1.1, 14.9 s for both layouts.

The coplanar layout is rejected and kept: the two bearing pairs each share
62.24838792139751 mm³ and 62.24838877691439 mm³, over the 1e-6 mm³ limit, and no other
check fails. The staggered pair (+3 mm driven, −3 mm driver) passes with zero common volume
in all 28 pairwise checks, 60 of 60 solids re-imported, relative volume error 4.04e-14 and
maximum solid centroid shift 8.46e-12 mm.

The gear moves from mid-span to an offset station, so the shaft screens are re-evaluated at
the new load positions with the original limits. None fails. At the 18 mm station the driver
shaft reaches 94.015 MPa and 9.765 µm with a 169.840 N / 254.759 N basic rating requirement;
at the 12 mm station the driven shaft reaches 73.943 MPa and 9.765 µm with 320.977 N /
213.985 N. The mid-span values of the coplanar layout are 95.960 / 76.401 MPa and
10.298 µm. Modelled masses are 7.281 g and 1.332 g for the gears, 6.011 g per shaft and
5.348 g per modelled bearing race.

Numeric fields reproduce exactly on a rerun, but the STEP bytes do not: OCCT writes export
metadata into the file, so the recorded SHA-256 identifies the committed artifact and not a
regeneration. `tests/test_axial_stage.py` checks that the committed report still matches the
bytes of its own artifacts and the current sources.

## Limitations

- Assumed shaft density 7850 kg/m³, 2 mm shaft extension past each bearing, and the offsets in
  `examples/axial-stage.json` are development inputs, not sourced design data.
- One static pose per layout: no linkage, key, retainer, spacer, housing, bearing rating,
  fatigue, lubrication or fit verification, and no torque transmission through the nominal
  line-to-line seats.
- The bearing solids are the separate cq_warehouse geometry, not a rated catalogue part; the
  table mass is recorded but no dynamic capacity is claimed.
