# E011 — Torque-driven forward dynamics

For a one-DOF planar graph, use the implicit constraints to calculate tangent q'(theta) and curvature q''(theta), then reduce the rigid-body equations to a scalar effective inertia H = q'^T M q'. Solve H theta_ddot = q'^T F + motor_torque - damping*theta_dot - q'^T M q'' theta_dot². Integrate angle, velocity and motor work with fixed-step RK4, reconstruct body positions, velocities and accelerations. Constant world-frame COM loads and gravity are included. Reject ill-conditioned graphs and overly large angular steps. No independent physical or external solver validation.

The new run task forward_graph accepts mechanism, dt_s, steps, motor_torque_nm, motor_damping_nms, initial_omega_rad_s. Status trajectory_solved means a numerical trajectory was obtained, not that the motor meets requirements.

## Reproduction

```python
from mechforge.compiler import search
from mechforge.compiler_examples import requirements
from mechforge.forward import simulate
g = search(requirements(.4,2.))['winner']['mechanism']
g['loads'] = [{'body':'slider','wrench_com':[15,0,0]}]
for torque in (.8,1.6):
    for dt in (.0005,.00025):
        result = simulate(dict(mechanism=g,dt_s=dt,steps=round(.1/dt),
            motor_torque_nm=torque,motor_damping_nms=.04,initial_omega_rad_s=0.))
        print(result['summary'])
```

## Local evidence

All cases start from rest; duration 0.1 s, constant signed 15 N load along slider, 0.04 N*m*s/rad damping. At 0.8 N*m and 0.25 ms step, final theta 0.1352181285470777 rad, omega 2.4774191529164268e-06 rad/s; energy balance max residual 1.3104483299400393e-06 J. At 1.6 N*m and 0.25 ms, theta 2.090555330417148 rad, omega 16.881099264521158 rad/s; residual 6.316971973466257e-06 J. Coarse 0.5 ms case residuals 2.4698964731222073e-05 and 0.00011490748212200641 J respectively; final states agree closely on refinement. This is a short simulated transient, not proof of permanent stall or motor suitability. Five tests passed locally: constant torque and inertia analytical solution, pendulum initial acceleration and step refinement, geared yoke kinematics and energy, excessive step rejection, run integration. Prior 17 graph/compiler tests passed in earlier batches this turn; full older suite not rerun.

## Limits
Ideal one-DOF constraints, no actual motor speed–torque curve, electrical model, contact, gear teeth, compliance, event handling or guaranteed error bounds. No manufacturing or actuator certification. Explicit example loads/damping are illustrative; CAD masses are partial proxies. No paid service or CI.
