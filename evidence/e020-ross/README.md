# E020 ROSS evidence

Backend: ross-rotordynamics 3.0.0 (PyPI, Apache-2.0; an earlier version of this file said MIT, which was wrong), Python 3.12.16, NumPy 2.5.5, SciPy 1.18.1, `structural`
profile, worker `mechforge/workers/ross_rotor.py`, task `rotor_modal`.
Command: `python -m mechforge.rotor_examples run OUT`. Tolerances fixed in `mechforge/rotor_examples.py`
before the first run; both requests passed on that first run.

| Case | Quantity | ROSS | Reference | Difference |
|---|---|---|---|---|
| plain shaft d10 x 300 mm, pinned | mode 1 at rest | 1416.07 rad/s | 1417.99 closed-form EB; 1417.98 native EB FE | 0.13 % |
| | mode 2 at rest | 5641.72 rad/s | 5671.95 closed form; 5671.81 native | 0.53 % |
| | 1X critical speed near mode 1 | 1417.04 rad/s | mode 1 at rest | 0.07 % |
| Jeffcott rotor (60 x 10 mm disk at mid-span) | mode 1 at rest | 772.93 rad/s | 773.86 native EB FE | 0.12 % |
| | mode 2 at rest | 4994.61 rad/s | 5012.00 native | 0.35 % |
| | 1X critical speed near mode 1 | 773.08 rad/s | mode 1 at rest | 0.02 % |
| | Campbell 0 -> 2000 rad/s, mode 2 | backward 4994.6 -> 4523.6, forward 4994.6 -> 5450.3 rad/s | gyroscopic split expected (disk tilts in mode 2) | as expected |

ROSS is below the Euler-Bernoulli references because it includes shear deformation and shaft rotary
inertia (Timoshenko); the estimated size of that effect for L/d = 30 is about 0.2 % for mode 1 and
0.7 % for mode 2, consistent with the differences above.

Audit notes:
- `ross-rotordynamics` 3.0.0 installs `ccp-performance`, which pulls CoolProp, ctREFPROP and
  `google-generativeai`. None of them is used here and no API key is configured. At import and at
  exit CoolProp tries to load `librefprop.so` from the current working directory and prints to
  stdout. Workers now run in a fresh empty temporary directory, and the ROSS worker sends that
  output to stderr and exits without interpreter teardown so stdout holds only the JSON result.
