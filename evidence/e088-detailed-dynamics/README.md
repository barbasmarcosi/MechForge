# E088 — Dynamics with detailed joint mass properties

The required `detailed_dynamics` check re-imports the verified E087
plates and pins. Plate densities come from the BOM and the request gives
the pin density and source. Each pin is rigidly carried by the body used
for its swept assembly envelope. The solver combines the part inertias
about the new center of mass and shifts body coordinates and joint
anchors together. A fixed-angle translating load retains its original
application point through a wrench transformation.

The new graph runs through the native solver and an independent Chrono
comparison. The transferred loads then recheck the existing support force
caps and the sampled input torque limit. The clearance calculation remains
conditional on the declared continuous caps and displacement bounds.

| Development case | Updated masses | Peak sampled input torque | Result |
|---|---|---:|---|
| Crank-to-rod pin | Crank 1.944 to 2.924 g, rod 2.527 to 2.576 g | 0.039776 N·m | Verified |
| Rod-to-slider pin | Slider 9.072 to 10.890 g, rod 2.527 to 2.576 g | 0.039685 N·m | Verified |
| Rod-to-slider with a 0.952 N guide cap | Same detailed masses | 0.039685 N·m | Failed. Guide reaction reaches 0.956 N |

The adverse fixture passes the nominal response and clearance gates.
Its second Chrono comparison and Newton–Euler transfer pass and retain
the evidence that contradicts the support cap. The 43-artifact runs include
the material sources, STEP hashes and both dynamics passes. The model
retains an ideal planar joint and a sourced synthetic pin density.
Elastic contact, retention and fatigue remain open.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-detailed-dynamics-crank.json --out build/e088-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e088-replay
```

[Mass and force results](summary.json) · [Crank](crank.zip) ·
[Slider](slider.zip) · [Rejected force cap](reaction-limit.zip)
