"""E017: optional SciPy full-coordinate dynamics, compared with native RK4.
SI coordinates: x/y in m, angle in rad, COM loads in N and N*m.
"""
import importlib.util
import importlib.metadata
import math


MODULES = {'scipy': 'scipy', 'chrono': 'pychrono', 'pint': 'pint',
           'cadquery': 'cadquery', 'cq_gears': 'cq_gears', 'cq_warehouse': 'cq_warehouse',
           'sympy': 'sympy', 'gmsh': 'gmsh', 'fcl': 'fcl'}


def probe():
    result = {}
    for name, module in MODULES.items():
        found = importlib.util.find_spec(module) is not None
        try:
            version = importlib.metadata.version(module)
        except importlib.metadata.PackageNotFoundError:
            version = None
        result[name] = {'module': module, 'status': 'module_found' if found else 'unavailable', 'distribution_version': version}
    return result


METRICS = ('position_m', 'angle_rad', 'velocity_m_s', 'omega_rad_s',
           'acceleration_m_s2', 'alpha_rad_s2', 'work_j', 'constraint_position_scaled',
           'constraint_velocity_scaled_s', 'energy_residual_j')


def search(spec):
    import numpy as np
    import scipy
    from scipy.integrate import solve_ivp
    from scipy.linalg import solve
    from .planar import Mechanism
    from .forward import simulate

    if set(spec) != {'forward', 'tolerances', 'rtol', 'atol'}:
        raise ValueError('Expected forward, tolerances, rtol and atol')
    f, limits = spec['forward'], spec['tolerances']
    def positive(x):
        return type(x) in (int, float) and math.isfinite(x) and x > 0
    if set(limits) != set(METRICS) or not all(positive(v) for v in limits.values()):
        raise ValueError('Explicit positive tolerances required for every metric')
    rtol, atol = spec['rtol'], spec['atol']
    if not positive(rtol) or not 1e-12 <= rtol <= 1e-5 or not positive(atol) or not 1e-14 <= atol <= 1e-6:
        raise ValueError('Invalid integrator tolerance budget')
    if set(f) != {'mechanism','dt_s','steps','motor_torque_nm','motor_damping_nms','initial_omega_rad_s'}:
        raise ValueError('Invalid forward request fields')
    if type(f['steps']) is not int or not 1 <= f['steps'] <= 500:
        raise ValueError('External comparison capped at 500 samples')
    reference = simulate(f)  # validates input and retains the entire native trajectory
    m = Mechanism(f['mechanism']); n = m.n; driver = m.index[m.driver] + 2
    q0 = m.initial.copy(); _, J, _ = m.equations(q0, q0[driver])
    rhs = np.zeros(n); rhs[-1] = f['initial_omega_rad_s']
    v0, _ = m.solve_linear(J, rhs)
    force = m.external.copy()
    for i in range(0,n,3):
        force[i:i+2] += m.mass[i]*m.gravity
    inv_mass = 1/m.mass; evaluations = 0

    def state(y):
        q, v = y[:n], y[n:2*n]
        g, jac, bias = m.equations(q, q[driver], v)
        # Remove the prescribed driver row: torque, not angle, drives this system.
        # Schur complement of M*a - J.T*lambda = F; J*a = -bias.
        C = jac[:-1]/m.row_scale[:-1,None]
        scaled_bias = bias[:-1]/m.row_scale[:-1]
        A = (C*inv_mass)@C.T
        if np.linalg.cond(A) > 1e12:
            raise ValueError('Ill-conditioned external constraint system')
        applied = f['motor_torque_nm']-f['motor_damping_nms']*v[driver]
        F = force.copy(); F[driver] += applied
        free = inv_mass*F
        lam = solve(A, -scaled_bias-C@free, assume_a='pos')
        a = free+inv_mass*(C.T@lam)
        energy = float(.5*(m.mass*v)@v-force@q)
        return a, applied*v[driver], energy, float(np.max(abs(g[:-1]/m.row_scale[:-1]))), float(np.max(abs(C@v)))

    def ode(t, y):
        nonlocal evaluations
        evaluations += 1
        if evaluations > 25000:
            raise RuntimeError('External derivative evaluation budget exceeded')
        a, power, _, _, _ = state(y)
        return np.r_[y[n:2*n],a,power]

    times = np.arange(f['steps']+1)*f['dt_s']
    sol = solve_ivp(ode, (0,float(times[-1])), np.r_[q0,v0,0.], method='DOP853',
                    t_eval=times, max_step=f['dt_s'], rtol=rtol, atol=atol)
    if not sol.success or len(sol.t) != len(times):
        raise RuntimeError('External integration failed: '+sol.message)
    rows = []; metrics = dict.fromkeys(METRICS,0.); energy0 = state(sol.y[:,0])[2]
    xy = np.arange(n)%3 != 2
    for t, y, ref in zip(sol.t,sol.y.T,reference['rows']):
        q,v = y[:n],y[n:2*n]; a,_,energy,position,velocity = state(y)
        residual = energy-energy0-y[-1]
        values = [np.max(abs((q-ref['q'])[xy])),np.max(abs((q-ref['q'])[~xy])),
                  np.max(abs((v-ref['v'])[xy])),np.max(abs((v-ref['v'])[~xy])),
                  np.max(abs((a-ref['a'])[xy])),np.max(abs((a-ref['a'])[~xy])),
                  abs(y[-1]-ref['motor_net_work_j']),position,velocity,abs(residual)]
        for key,value in zip(METRICS,values):
            if not math.isfinite(value): raise ValueError('Nonfinite comparison metric')
            metrics[key] = max(metrics[key],float(value))
        rows.append({'time_s':float(t),'q':q.tolist(),'v':v.tolist(),'a':a.tolist(),
                     'motor_net_work_j':float(y[-1]),'energy_j':energy,'energy_balance_error_j':float(residual),
                     'constraint_position_scaled':position,'constraint_velocity_scaled_s':velocity})
    failed = [key for key in METRICS if metrics[key] > limits[key]]
    summary = {'status':'comparison_failed' if failed else 'comparison_passed',
               'max_errors':metrics,'tolerances':limits,'failed_metrics':failed,
               'derivative_evaluations':evaluations,'integrator':'DOP853','rtol':rtol,'atol':atol}
    return {'schema_version':1,'backend':{'scipy':scipy.__version__,'numpy':np.__version__},
            'winner':None if failed else summary,'summary':summary,'body_order':m.ids,
            'external_rows':rows,'reference':reference,'availability':probe(),
            'limitations':['External numerical integration and full-coordinate constrained acceleration, but shared planar constraint geometry/Jacobian/bias and initial velocity; not independent physical validation.',
                           'Ideal one-DOF rigid planar graphs, no contact, backlash, spatial bodies or continuous error guarantees. Constraint drift is measured, not projected away.',
                           'Comparison tolerances are input requirements; passing is not design acceptance. PyChrono availability is only a module probe, not an executed simulation.']}
