# E051 — IR winner transfer to PyChrono (2026-12-13)

Development comparison. Transfer the E046 240-sample grid winner and E048
redesign through the IR compiler, preserving all masses, loads, poses,
rotary constraints, rpm and sample counts. Use the pre-existing E017
prescribed-speed tolerances and 100 HHT substeps unchanged. Require every
gated metric to pass including 0.001 N per revolute force component and
0.00001 N m drive torque. The initial unsolved reaction is excluded as in
E017. Check the slider joint is present in every compared row. Report any
failure. This checks shared ideal models, not the pressure proxy or hardware.

## Results

Revision 9c6194c. Windows exported the comparison inputs. WSL2 Ubuntu ran
PyChrono 10.0.0 build py312h98ab86c_1198 with Python 3.12.16 and NumPy 2.5.5.
Both passed all nine metrics. Every one of the 240 noninitial rows of each
design contains joint 4, the slider pin. Maximum component error across
revolutes was below 6.46e-8 N and maximum torque error below 1.43e-9 N m.
Chrono reported 23.12 s for grid and 18.39 s for redesign. The sampled
agreement does not change E049's sensitivity result.

From the root, generate fresh inputs with the core interpreter. Run the last
two commands with the WSL environment described in DEVELOPMENT_STATE.md.

```sh
python -m mechforge.ir_chrono evidence/e046-pin/240 build/grid.json
python -m mechforge.ir_chrono evidence/e048-pressure/redesign build/redesign.json
python -m mechforge.run execute build/grid.json --out build/grid-replay
python -m mechforge.run execute build/redesign.json --out build/redesign-replay
```
