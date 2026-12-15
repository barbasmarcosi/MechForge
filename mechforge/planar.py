"""Composed planar rigid bodies: revolute, prismatic, point-on-line and angular-ratio constraints.
SI units, prescribed angle driver, ideal joints. Body origins are centers of mass.
"""
import math
import numpy as np


def rot(t):
    c,s=math.cos(t),math.sin(t)
    return np.array([[c,-s],[s,c]])


def perp(v):
    return np.array([-v[1],v[0]])


def vector(x,n):
    v=np.asarray(x,dtype=float)
    if v.shape!=(n,) or not np.isfinite(v).all(): raise ValueError('Invalid vector')
    return v


class Mechanism:
    def __init__(self,spec):
        if spec['schema_version']!=1: raise ValueError('Unsupported planar schema')
        bodies=spec['bodies']; self.ids=[b['id'] for b in bodies]
        if not 1<=len(bodies)<=12 or len(set(self.ids))!=len(bodies) or 'ground' in self.ids or any(not isinstance(i,str) or not i for i in self.ids): raise ValueError('Invalid body IDs/count')
        self.index={name:3*i for i,name in enumerate(self.ids)}; self.n=3*len(bodies)
        self.initial=np.concatenate([vector(b['pose'],3) for b in bodies])
        self.mass=np.array([v for b in bodies for v in (b['mass_kg'],b['mass_kg'],b['inertia_kg_m2'])],dtype=float)
        if not np.isfinite(self.mass).all() or (self.mass<=0).any(): raise ValueError('Positive mass and COM inertia required')
        self.joints=spec['joints']; self.driver=spec['driver_body']; self.scale=float(spec['length_scale_m'])
        if self.driver not in self.index or not math.isfinite(self.scale) or self.scale<=0: raise ValueError('Invalid driver/scale')
        self.row_scale=[]
        for j in self.joints:
            if j['a']==j['b'] or any(k not in self.index and k!='ground' for k in (j['a'],j['b'])): raise ValueError('Invalid joint incidence')
            kind=j['kind']
            if kind=='angle_ratio':
                if not math.isfinite(j['ratio']) or j['ratio']==0 or not math.isfinite(j['offset_rad']): raise ValueError('Invalid angular ratio')
                self.row_scale.append(1.); continue
            vector(j['anchor_a_m'],2); vector(j['anchor_b_m'],2)
            if kind=='revolute': self.row_scale.extend([self.scale]*2)
            elif kind in ('prismatic','point_on_line'):
                axis=vector(j['axis_a'],2)
                if abs(np.linalg.norm(axis)-1)>1e-9: raise ValueError('Unit axis required')
                self.row_scale.append(self.scale)
                if kind=='prismatic':
                    if not math.isfinite(j['relative_angle_rad']): raise ValueError('Invalid relative angle')
                    self.row_scale.append(1.)
            else: raise ValueError('Unsupported joint')
        self.row_scale=np.array(self.row_scale+[1.]); self.col_scale=np.tile([self.scale,self.scale,1.],len(bodies))
        if len(self.row_scale)!=self.n: raise ValueError('Require exactly one nominal DOF before driver')
        self.gravity=vector(spec['gravity_m_s2'],2); self.external=np.zeros(self.n)
        for load in spec.get('loads',[]):
            i=self.index[load['body']]; self.external[i:i+3]+=vector(load['wrench_com'],3)

    def frame(self,name,q,v):
        e=np.zeros(self.n); J=np.zeros((2,self.n))
        if name=='ground': return np.zeros(2),0.,0.,J,e
        i=self.index[name]; J[:,i:i+2]=np.eye(2); e[i+2]=1
        return q[i:i+2],q[i+2],v[i+2],J,e

    def point(self,name,anchor,q,v):
        x,t,w,J,e=self.frame(name,q,v); r=rot(t)@anchor
        return x+r,J+np.outer(perp(r),e),-w*w*r

    def equations(self,q,theta,v=None):
        if v is None: v=np.zeros(self.n)
        values=[]; jac=[]; bias=[]
        for j in self.joints:
            a,b=j['a'],j['b']
            if j['kind']=='angle_ratio':
                _,ta,_,_,ea=self.frame(a,q,v); _,tb,_,_,eb=self.frame(b,q,v)
                values.append(tb-j['ratio']*ta-j['offset_rad']); jac.append(eb-j['ratio']*ea); bias.append(0.); continue
            pa,Ja,ba=self.point(a,j['anchor_a_m'],q,v); pb,Jb,bb=self.point(b,j['anchor_b_m'],q,v)
            D=pb-pa; J=Jb-Ja; B=bb-ba
            if j['kind']=='revolute': values.extend(D); jac.extend(J); bias.extend(B); continue
            _,ta,wa,_,ea=self.frame(a,q,v); _,tb,_,_,eb=self.frame(b,q,v)
            normal=rot(ta)@perp(j['axis_a']); dn=perp(normal)
            values.append(normal@D); jac.append(normal@J+(dn@D)*ea)
            bias.append(normal@B+2*wa*(dn@(J@v))-wa*wa*(normal@D))
            if j['kind']=='prismatic':
                values.append(tb-ta-j['relative_angle_rad']); jac.append(eb-ea); bias.append(0.)
        i=self.index[self.driver]+2; e=np.zeros(self.n); e[i]=1
        values.append(q[i]-theta); jac.append(e); bias.append(0.)
        return np.array(values),np.array(jac),np.array(bias)

    def scaled(self,J): return J*self.col_scale[None,:]/self.row_scale[:,None]

    def solve_linear(self,J,rhs):
        A=self.scaled(J); cond=float(np.linalg.cond(A))
        if not math.isfinite(cond) or cond>1e9: raise ValueError('Singular or ill-conditioned constraint graph')
        return self.col_scale*np.linalg.solve(A,rhs/self.row_scale),cond

    def position(self,theta,guess):
        q=guess.copy()
        for _ in range(30):
            f,J,_=self.equations(q,theta); err=np.linalg.norm(f/self.row_scale,np.inf)
            delta,cond=self.solve_linear(J,-f)
            if err<1e-11: return q,float(err),cond
            for k in range(12):
                trial=q+delta/2**k
                if np.linalg.norm(self.equations(trial,theta)[0]/self.row_scale,np.inf)<err: q=trial; break
            else: raise ValueError('Position continuation failed')
        raise ValueError('Position iteration budget exceeded')

    def simulate(self,rpm,samples,*,motor_revolutions=1,periodic=True):
        if not math.isfinite(rpm) or rpm<=0 or type(samples) is not int or not 72<=samples<=3600: raise ValueError('Invalid rpm/sample budget')
        if (type(motor_revolutions) not in (int, float) or not math.isfinite(motor_revolutions)
                or motor_revolutions <= 0 or type(periodic) is not bool):
            raise ValueError('Expected positive motor revolutions and an explicit periodic flag')
        omega=rpm*2*math.pi/60; theta0=self.initial[self.index[self.driver]+2]; q=self.initial.copy()
        span=2*math.pi*motor_revolutions
        if np.linalg.norm(self.equations(q,theta0)[0]/self.row_scale,np.inf)>1e-9: raise ValueError('Initial assembly must satisfy constraints')
        force=self.external.copy()
        for i in range(0,self.n,3): force[i:i+2]+=self.mass[i]*self.gravity
        rows=[]; rhs=np.zeros(self.n); rhs[-1]=omega; vmax=0.; amax=0.
        for k in range(samples+1):
            theta=theta0+span*k/samples; q,err,cond=self.position(theta,q)
            _,J,_=self.equations(q,theta); v,_=self.solve_linear(J,rhs)
            _,_,bias=self.equations(q,theta,v); acc,_=self.solve_linear(J,-bias)
            # J.T lambda = generalized constraint forces (driver last).
            lam=np.linalg.solve(J.T,self.mass*acc-force); torque=float(lam[-1])
            power_error=float(abs((self.mass*acc)@v-force@v-torque*omega))
            vmax=max(vmax,float(np.linalg.norm((J@v-rhs)/self.row_scale,np.inf)))
            amax=max(amax,float(np.linalg.norm((J@acc+bias)/self.row_scale,np.inf)))
            rows.append({'theta_rad':theta,'q':q.tolist(),'v':v.tolist(),'a':acc.tolist(),'driver_torque_nm':torque,'constraint_multipliers':lam.tolist(),'scaled_position_error':err,'scaled_jacobian_condition':cond,'power_error_w':power_error})
            q=q+v*(span/samples/omega) # continuation predictor
        closure=None
        if periodic:
            diff=np.array(rows[-1]['q'])-np.array(rows[0]['q']); diff[2::3]=(diff[2::3]+math.pi)%(2*math.pi)-math.pi
            closure=float(np.linalg.norm(diff/self.col_scale,np.inf))
            if closure>1e-7: raise ValueError('Assembly did not close over the declared periodic horizon')
        return {'body_order':self.ids,'rows':rows,'summary':{'samples':samples,'closure_scaled':closure,'max_scaled_position_error':max(r['scaled_position_error'] for r in rows),'max_scaled_velocity_error_per_s':vmax,'max_scaled_acceleration_error_per_s2':amax,'max_scaled_jacobian_condition':max(r['scaled_jacobian_condition'] for r in rows),'max_power_error_w':max(r['power_error_w'] for r in rows),'peak_abs_driver_torque_nm':max(abs(r['driver_torque_nm']) for r in rows)}}


def search(spec):
    """Adapter for the existing auditable run contract; verifies a supplied graph."""
    if set(spec)!={'mechanism','rpm','samples'}: raise ValueError('Expected mechanism, rpm and samples')
    result=Mechanism(spec['mechanism']).simulate(spec['rpm'],spec['samples'])
    return {'schema_version':1,'backend':{'numpy':np.__version__},'winner':result['summary'],**result,
            'limitations':['Planar rigid-body graph, exactly one nominal DOF, constant prescribed speed, one input revolution, periodic assembly required.','Ideal bilateral joints and angular ratios, no contact, friction, compliance, gear teeth, CAD or manufacturing verification. Constraint multipliers have mixed units; not certified bearing loads.','Numerical continuation and sampled peaks, not global singularity exclusion or certified torque bounds.']}
