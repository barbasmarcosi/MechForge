# E054 — axial placement of the E043 linkage beside the E028 stage, 2026-12-13

The compiled linkage (E043 geometry: crank radius 20 mm, rod 60 mm, 3 mm link plates,
4 mm slider block, 6 mm pin holes, aluminium 2700 kg/m³) is a coplanar ideal model. The
E028 stage puts its gear pair on the driven shaft at the gear midplane. Mounting the
linkage on that shaft needs a declared axial stack, and the stack has to clear the gear
faces and the two bearing pairs that E053 fixed at ±3 mm.

## Declared before the run

Source: the verified E028 run2 folders `1_stage`, `2_gears` and `3_hardware`; stage span
30 mm, bearing offset +3 mm (the accepted E053 layout), gear width from the run, bearing
width B from the component record, shaft extension 2 mm beyond each bearing. Samples: 72
crank angles, of which every 6th (12) uses exact solid checks; all other samples use the
kinematic poses only. Acceptance, fixed before running:

- every pairwise common volume at most 1e-6 mm³;
- minimum distance between the linkage plates, between the plates and the gears, and to
  the gear and bearing faces at least 0.5 mm;
- the whole stack inside one free axial span between gear face and bearing inner face.

Two declared layouts: `coplanar` (crank, rod and slider all in the gear's band, the naive
default) and `stacked` (crank face at 2.8 mm, rod face at 6.4 mm, slider face at 10.0 mm,
all above the gear). The two gears are an intended tooth mesh, so their pair is checked
for common volume once (their relative pose is static) but excluded from the clearance
requirement. A pair separated along z has its axial separation as a certified lower bound
on the 3D distance; only pairs sharing a z band use exact solids.

## Limitations

- One declared stack per layout; no pin, key or guide hardware, and the slider has no guide.
- The plates are the compiler's CAD mass proxies, not manufactured brackets.
- For pairs separated along z the axial lower bound holds over the whole cycle: the plates
  rotate about z inside their bands, so the separation is a pose-independent geometric
  invariant, not a sampling artifact. Sampling limits only pairs sharing a band, which is
  where the coplanar layout was rejected.
- Dynamic poses come from the ideal planar solver; no gravity deflection or clearance of the
  linkage to itself through the pin hardware is modelled.

## Results, run of 2026-12-13

Command, from the repository root with the cad profile:

```powershell
build/cad/Scripts/python.exe -m mechforge.linkage_layout evidence/e028-transmission/run2 examples/linkage-layout.json evidence/e054-linkage-layout
```

CadQuery 2.8.0, cadquery-ocp 7.9.3.1.1, 27.5 s. The coplanar layout is rejected and kept:
its plates share the gear band and each other, the maximum common volume is 889.646 mm³
(crank/rod 254.469, rod/slider and both plates against both gears), the minimum distance is
exactly 0 at pose 0, and the stack also falls outside the free span. The stacked layout
passes everything: zero common volume in all pairs and poses checked, and a minimum
distance of 0.6 mm as a certified axial lower bound (rod face to slider face), above the
declared 0.5 mm. Because the plates rotate about z inside their bands, that bound holds
over the entire cycle, not only at the checked samples. Its extent, 2.8 mm to 14.0 mm
above the gear midplane, sits inside the
free span 2.5 mm to 15.0 mm between the gear face and the upper bearing inner face. The
intended gear mesh has zero common volume at its static pose.

The free span below the gear, −9.0 mm to −2.5 mm, is only 6.5 mm wide, so the 11.2 mm
stack cannot go there; above the gear is the only side that fits. The stack also fits with
0.5 mm to spare before the bearing, but the shaft ends 3 mm past the bearing outer face,
so a retainer or bearing lock would need that space first.

Numeric fields reproduce on a rerun; the STEP bytes do not (OCCT export metadata), and the
recorded SHA-256 pins the committed artifacts, as documented in
[evidence integrity](../../docs/EVIDENCE_INTEGRITY.md).
