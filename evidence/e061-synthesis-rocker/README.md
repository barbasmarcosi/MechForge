# E061 — four-bar rocker family in the IR and the grammar (E021 + E022), 2026-12-14

E021's open gap was four-bar and rotary output families. This experiment adds the `rocker`
converter to the typed IR - a link pivoted to ground, driven through a coupler (rod) from a
crank: the classic crank-rocker four-bar - and the grammar production P7 that generates it.
The functional output is the rocker's angular stroke over the motor cycle.

## Declared before the run

Requirement `examples/synthesis-rocker.json`: motor 60 rpm direct drive (1 cycle per motor
rev), crank 20 mm, coupler 80 mm, rocker pivot at (90, 30) mm, rocker length 70 mm, declared
assembly branch +1, angular stroke gate 0.5-0.7 rad, load 2 N·x on the rocker body, driver
peak torque at most 0.5 N·m, verification tolerances pose 1e-9 and torque 1e-8 N·m. The
geometry passes the Grashof crank-rocker test: ground 94.9 mm, links 20 / 80 / 70 mm, minimum
transmission angle 59.4° from `mechforge.fourbar`'s exact criterion.

## Results

- 3 architectures generated (direct drive and the two single-stage chains), 2 rejected by the
  frequency prefilter before any simulation, 1 feasible and independently verified: the
  direct-drive four-bar.
- The solver and the closed-form circle intersection agree to pose error 7.5e-13 and torque
  error 1.3e-11 N·m, inside the declared tolerances.
- Closed-form angular stroke 0.5895 rad over the cycle; `mechforge.fourbar`'s sampled estimate
  of the same linkage gives 33.78° = 0.590 rad (its own limitation says the sweep is
  angular-sampling estimated), so the two independent paths agree within that sampling
  resolution.
- Peak rocker angular speed 2.03 rad/s; driver peak torque 0.0133 N·m, far inside the gate.
- The invalid cases fail closed: branch 0 is rejected by validation, and a rocker pivot placed
  on the crank pin produces no non-singular assembly at phase 0 and is recorded as a failed
  candidate, not silently dropped.

## What this closes and what remains

The four-bar family is now expressible in the IR, evaluated by the same acceptance path as
every other converter, and generable by the grammar (production P7). Remaining for E021/E022:
continuous-rotation shaft outputs, more rocker parameters as grid options (crank phases,
ground positions in general orientation), robust synthesis with sourced limits, and the
held-out comparison once benchmark sources are named.
