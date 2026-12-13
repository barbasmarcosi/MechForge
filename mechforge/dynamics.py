"""Prescribed-speed planar rigid-body inverse dynamics, SI units."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from .fourbar import Design


def perp(v):
    return np.array([-v[1], v[0]])


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def kinematics(d, theta, omega):
    """Differentiate vector loop closure twice; constant input speed."""
    a, b, _, _ = d.pose(theta)
    o = np.zeros(2)
    a, b, g = np.array(a)/1000, np.array(b)/1000, np.array([d.ground/1000, 0.])
    u, v, w = a-o, b-a, b-g
    jac = np.column_stack((perp(v), -perp(w)))
    wa = omega*perp(u)
    aa = -omega**2*u
    wp, wr = np.linalg.solve(jac, -wa)
    ap, ar = np.linalg.solve(jac, -aa+wp**2*v-wr**2*w)
    vb = wr*perp(w)
    ab = ar*perp(w)-wr**2*w
    return [(o,a,wa/2,aa/2,omega,0.),
            (a,b,(wa+vb)/2,(aa+ab)/2,wp,ap),
            (g,b,vb/2,ab/2,wr,ar)]


def state(d, theta, omega, masses, gravity, damping, inertias=None, external_torque=0.):
    links = kinematics(d, theta, omega)
    if inertias is None:
        inertias = [m*np.dot(q-p,q-p)/12 for m,(p,q,*_) in zip(masses,links)]
    elif len(inertias)!=3 or any(not math.isfinite(I) or I<=0 for I in inertias):
        raise ValueError("Three positive finite inertias required")
    if not math.isfinite(external_torque): raise ValueError("Invalid external torque")
    load = external_torque-damping*links[2][4]
    grav = np.array([0.,-gravity])
    def residual(x):
        f0,fa,fb,fg = x[:2],x[2:4],x[4:6],x[6:8]
        forces = [(f0,fa),(-fa,fb),(fg,-fb)]
        torques = [x[8],0.,load]
        out = []
        for m,I,(p,q,_,acc,_,alpha),(fp,fq),t in zip(masses,inertias,links,forces,torques):
            center=(p+q)/2
            out.extend(fp+fq+m*grav-m*acc)
            out.append(cross(p-center,fp)+cross(q-center,fq)+t-I*alpha)
        return np.array(out)
    rhs=residual(np.zeros(9))
    mat=np.column_stack([residual(e)-rhs for e in np.eye(9)])
    x=np.linalg.solve(mat,-rhs)
    energy=sum(0.5*m*np.dot(vel,vel)+0.5*I*rate**2+m*gravity*(p[1]+q[1])/2
               for m,I,(p,q,vel,_,rate,_) in zip(masses,inertias,links))
    rate_energy=sum(m*np.dot(vel,acc)+I*rate*alpha+m*gravity*vel[1]
                    for m,I,(_,_,vel,acc,rate,alpha) in zip(masses,inertias,links))
    power=x[8]*omega+load*links[2][4]
    return {'input_torque_nm':float(x[8]), 'rocker_speed_rad_s':float(links[2][4]),
            'joint_forces_n':{name:float(np.linalg.norm(x[i:i+2])) for name,i in [('O',0),('A',2),('B',4),('G',6)]},
            'energy_j':float(energy),'energy_rate_w':float(rate_energy),'external_power_w':float(power),
            'max_balance_residual':float(np.max(np.abs(residual(x))))}


def simulate(spec):
    d=Design(**spec['design_mm'])
    d.metrics(360)  # fail if a full cycle is geometrically impossible
    omega=spec['rpm']*2*math.pi/60
    masses=spec['masses_kg']; gravity=spec['gravity_m_s2']; damping=spec['rocker_damping_nms']; n=spec['samples']
    if len(masses)!=3 or any(not math.isfinite(m) or m<=0 for m in masses):
        raise ValueError('Three positive moving-link masses required')
    if not all(math.isfinite(v) and v>=0 for v in (gravity,damping)) or not math.isfinite(omega) or omega<=0 or type(n) is not int or n<36:
        raise ValueError('Invalid operating conditions')
    rows=[]; h=1e-5; max_fd=0.
    for i in range(n):
        t=2*math.pi*i/n
        row=state(d,t,omega,masses,gravity,damping)
        plus=state(d,t+h,omega,masses,gravity,damping)['energy_j']
        minus=state(d,t-h,omega,masses,gravity,damping)['energy_j']
        max_fd=max(max_fd,abs((plus-minus)*omega/(2*h)-row['external_power_w']))
        rows.append({'theta_deg':360*i/n,**row})
    report={'spec':spec,'numpy_version':np.__version__,'peak_abs_input_torque_nm':max(abs(r['input_torque_nm']) for r in rows),
            'peak_joint_forces_n':{j:max(r['joint_forces_n'][j] for r in rows) for j in ['O','A','B','G']},
            'max_power_balance_error_w':max(abs(r['energy_rate_w']-r['external_power_w']) for r in rows),
            'max_finite_difference_power_error_w':max_fd,
            'max_force_moment_residual_mixed_si':max(r['max_balance_residual'] for r in rows),
            'limitations':['Prescribed constant speed, ideal planar revolute joints, uniform slender rods with assumed masses; not CAD-derived inertias.','No friction except modeled rocker damping, no contact, pin bending, strength, fatigue or experimental validation. Sampled peaks are not certified upper bounds.']}
    return {'summary':report,'samples':rows}


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('spec',type=Path); p.add_argument('--output',type=Path); a=p.parse_args()
    result=simulate(json.loads(a.spec.read_text())); data=json.dumps(result,indent=2,allow_nan=False)+'\n'
    if a.output: a.output.write_text(data)
    else: print(data,end='')
