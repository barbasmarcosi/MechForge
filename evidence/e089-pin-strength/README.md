# E089 — Preliminary pin strength checks from detailed reactions

The required `pin_strength` check takes a declared continuous force cap,
axial positioning allowance and sourced stress limits for each materialized
pin. It reads the matched joint actions from the detailed dynamics replay,
checks force equilibrium and compares the largest sampled reaction with
the declared cap. It measures axial engagement from verified STEP files and
uses the minimum pin radius after tolerance.

Nominal shear is force divided by the area of a single circular section.
Average bore pressure uses the pin diameter times effective plate engagement.
The declared cantilever model bounds the moment arm by the full axial plate
span with the positioning allowance and evaluates elastic bending using the
circular section modulus. [NASA projected bearing area](https://ntrs.nasa.gov/api/citations/19960029069/downloads/19960029069.pdf?attachment=true#page=13)
· [Beam bending equations](https://mechanics.ju.se/SolidMechanics/BeamTheory.html)

| Development case | Peak sampled joint force | Bending demand at the declared 4 N | Result |
|---|---:|---:|---|
| Crank-to-rod pin | 2.342 N | 5.768 MPa | Verified |
| Rod-to-slider pin | 2.341 N | 12.483 MPa | Verified |
| Crank-to-rod with reduced allowable | 2.342 N | 5.768 MPa | Failed under the declared 0.100 MPa bending limit |

The reduced-allowable case passes fit, clearance and detailed dynamics.
The strength stage rejects it because the sampled force gives a nominal
3.377 MPa bending demand within the assumed model. The source force cap,
allowables and joint material here are synthetic. The gate covers the stated
nominal model. Retention capacity, local contact stresses and fatigue remain
open.

```powershell
$env:MECHFORGE_ENV_ROOT = "$env:USERPROFILE/mamba"
build/cad/Scripts/python.exe -m mechforge.run execute examples/machine-pin-strength-crank.json --out build/e089-replay
build/cad/Scripts/python.exe -m mechforge.run verify build/e089-replay
```

[Demand and limits](summary.json) · [Crank](crank.zip) · [Slider](slider.zip) ·
[Rejected bending limit](bending-limit.zip)
