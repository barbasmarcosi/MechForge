"""Torque-driven one-DOF planar dynamics via reduced coordinates and RK4."""
import math
import numpy as np
from .planar import Mechanism


def simulate(spec, *, drive=None):
    m=Mechanism(spec['mechanism']); dt=spec['dt_s']; steps=spec['steps']
    torque=spec['motor_torque_nm']; damping=spec['motor_damping_nms']; omega=spec['initial_omega_rad_s']
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (dt,torque,damping,omega)) or not 0<dt<=.02 or damping<0 or type(steps) is not int or not 1<=steps<=2000:
        raise ValueError('Invalid integration parameters')
    theta=m.initial[m.index[m.driver]+2]; q=m.initial.copy()
    if 'initial_theta_rad' in spec:
        # start from another driver angle: given pose (e.g. the end of a previous segment) or walked to from the initial pose
        target=spec['initial_theta_rad']
        if type(target) not in (int,float) or not math.isfinite(target): raise ValueError('Invalid initial angle')
        if spec.get('initial_q') is not None:
            q=np.array(spec['initial_q'],dtype=float)
            if q.shape!=m.initial.shape or not np.isfinite(q).all(): raise ValueError('Invalid initial pose')
        else:
            n=max(1,math.ceil(abs(target-theta)/.05))
            for k in range(1,n+1): q,_,_=m.position(theta+(target-theta)*k/n,q)
        theta=float(target)
    if np.linalg.norm(m.equations(q,theta)[0]/m.row_scale,np.inf)>1e-9: raise ValueError('Initial assembly inconsistent')
    force=m.external.copy()
    for i in range(0,m.n,3): force[i:i+2]+=m.mass[i]*m.gravity
    rhs=np.zeros(m.n); rhs[-1]=1.
    def state(z,guess):
        angle,rate,work=z
        q,err,cond=m.position(angle,guess)
        _,J,_=m.equations(q,angle); tangent,_=m.solve_linear(J,rhs)
        _,_,bias=m.equations(q,angle,tangent); curvature,_=m.solve_linear(J,-bias)
        H=float((m.mass*tangent)@tangent)
        applied=(torque if drive is None else drive(rate))-damping*rate
        accel=(float(tangent@force)+applied-rate**2*float((m.mass*tangent)@curvature))/H
        v=tangent*rate; a=tangent*accel+curvature*rate**2
        energy=float(.5*(m.mass*v)@v-force@q)
        power=applied*rate
        if not all(math.isfinite(x) for x in (accel,H,energy,power)) or H<=0: raise ValueError('Non-finite dynamics')
        return np.array([rate,accel,power]),q,{'theta_rad':float(angle),'omega_rad_s':float(rate),'alpha_rad_s2':float(accel),'q':q.tolist(),'v':v.tolist(),'a':a.tolist(),'effective_inertia_kg_m2':H,'energy_j':energy,'motor_net_work_j':float(work),'applied_torque_nm':float(applied),'scaled_position_error':err,'scaled_jacobian_condition':cond}
    z=np.array([theta,omega,0.]); rows=[]
    method = spec.get('integrator', 'RK4')
    if method not in ('RK4', 'Radau', 'BDF'):
        raise ValueError('Expected RK4, Radau or BDF')
    if method != 'RK4':
        from scipy import __version__ as scipy_version
        from scipy.integrate import solve_ivp

        def derivative(_, current):
            nonlocal q
            # Implicit stages and rejected steps can revisit angles. Continue the
            # same assembly branch in bounded increments before each evaluation.
            angle = current[0]
            last = q[m.index[m.driver] + 2]
            count = max(1, math.ceil(abs(angle - last) / .05))
            if count > 20:
                raise ValueError('Adaptive trial left the local assembly branch')
            for index in range(1, count):
                q, _, _ = m.position(last + (angle - last) * index / count, q)
            dz, q, _ = state(current, q)
            return dz

        q0 = q.copy()
        times = np.linspace(0., steps * dt, steps + 1)
        sol = solve_ivp(derivative, (0., times[-1]), z, t_eval=times, method=method,
                        max_step=dt, rtol=spec.get('rtol', 1e-7), atol=spec.get('atol', 1e-9))
        if not sol.success:
            raise ValueError(method + ': ' + sol.message)
        q = q0
        for t, current in zip(sol.t, sol.y.T):
            derivative(t, current)
            _, q, row = state(current, q)
            rows.append({'time_s': float(t), **row})
    for i in range(steps+1) if method == 'RK4' else ():
        k1,q,row=state(z,q); rows.append({'time_s':i*dt,**row})
        if i==steps: break
        # Reject excessively large stage excursions rather than silently crossing branches.
        def stage(dz):
            if abs(dz[0])>.2: raise ValueError('Angular step too large; reduce dt')
            return state(z+dz,q)[0]
        k2=stage(dt*k1/2); k3=stage(dt*k2/2); k4=stage(dt*k3)
        dz=dt*(k1+2*k2+2*k3+k4)/6
        if abs(dz[0])>.2 or not np.isfinite(dz).all(): raise ValueError('Integration step rejected')
        z=z+dz
    initial=rows[0]['energy_j']
    for row in rows: row['energy_balance_error_j']=row['energy_j']-initial-row['motor_net_work_j']
    summary = {'steps':steps,'dt_s':dt,'duration_s':steps*dt,'final_theta_rad':rows[-1]['theta_rad'],'final_omega_rad_s':rows[-1]['omega_rad_s'],'max_energy_balance_error_j':max(abs(r['energy_balance_error_j']) for r in rows),'max_scaled_position_error':max(r['scaled_position_error'] for r in rows),'max_scaled_jacobian_condition':max(r['scaled_jacobian_condition'] for r in rows)}
    if method != 'RK4':
        summary.update(integrator=method, scipy=scipy_version, rhs_evaluations=sol.nfev)
    return {'body_order':m.ids,'rows':rows,'summary':summary}


def search(spec):
    if 'integrator' in spec:
        raise ValueError('The forward_graph v1 task supports fixed-step RK4')
    result=simulate(spec)
    return {'schema_version':1,'backend':{'numpy':np.__version__},'winner':result['summary'],**result,
            'limitations':['One-DOF rigid planar graph, ideal bilateral constraints and constant COM wrenches, constant motor torque plus linear viscous damping.','Fixed-step RK4, no event detection, contact, motor electrical model, friction beyond damping or guaranteed numerical error bounds. Energy residual is a diagnostic, not external validation.']}
