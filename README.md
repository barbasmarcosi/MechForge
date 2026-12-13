# MechForge

Requirements-to-Machine: experimental deterministic mechanical synthesis and verification under an AI engineering agent. Not a production engineering or safety certification system.

## Run
Python 3.10+ for the deterministic core:
```sh
python -m unittest discover -s tests -v
python -m mechforge examples/fourbar.json --output result.json
```
Optional CAD backend:
```sh
python -m pip install -r requirements-cad.txt
python -m mechforge.cad result.json build/cad --theta 90
```
E001 searches 180 four-bar candidates; E002 generates four parametric link plates, individual STEP files and a static compound STEP, then checks imported geometry against analytical dimensions. See docs/ROADMAP.md and docs/EXPERIMENTS.md.
No CI or paid services configured. License pending owner choice.

Cross-check the sampled synthesis with a closed-form geometric solution:
```sh
python -m mechforge.verify examples/fourbar.json
```

## E003 — Prescribed-speed inverse dynamics (optional NumPy)
```sh
python -m pip install -r requirements-dynamics.txt
python -m mechforge.dynamics examples/dynamics.json --output dynamics-result.json
```
The result contains every sampled position, input torque, joint reaction magnitudes, power balance and summary. This is an idealized rigid-body model, not a motor selection or structural safety certificate.
