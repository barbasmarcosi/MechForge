# E065 — Coupled startup with a common drive characteristic

The 62:1 comparison in the focused test uses the same intrinsic torque-speed line for the screen,
the equilibrium speed and the transient saturation. The gearhead clips the shaft torque and power
independently of the electrical slope. This experiment varies the integrator on the separate
35:1 example, at a declared efficiency of 0.81, 90 rpm target, 1.2 s startup and gain 4 N·m·s/rad.
The load, refinement limits and gate values are in the [archived request](request.json).

| Variant | Final rpm | Refined max energy residual, J | Peak transmitted torque, N·m | Declared transient gates |
|---|---:|---:|---:|---|
| Coupled RK4 | 61.626280 | 76.91 | 0.52944 | Failed |
| Coupled Radau | 90.754686 | 1.55e-11 | 0.31665 | Passed |
| Coupled BDF | 90.754686 | 1.11e-9 | 0.31665 | Passed |
| Zero-rotor Radau | 90.754666 | 1.38e-11 | 5.30000 | Rotor omission unverified |

The coupled inertia at the gearbox output is 1.20295e-4 kg·m². BDF and Radau evaluate the same
equations using different algorithms. Omitting inertia changes the estimated transient peak torque
by a factor of about 16.7 despite nearly identical terminal speed. The nominal static demand
passes its evaluated gates. The double demand fails the continuous torque limit. Each adaptive
coupled run includes one complete revolution after reaching target speed. The status remains
`verification_pending` for controller ratings, braking, overload duration and radial/axial loads.

```powershell
build/cad/Scripts/python.exe -m mechforge.electromech examples/electromech-maxon-integrators.json build/drive-replay
```

The [summary](summary.json) records source hashes, refinement, backend versions and the SHA-256
of the uncompressed [raw trajectories](screen.json.gz). E062 and E063 remain archived as published.
