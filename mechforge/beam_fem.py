"""Independent Euler-Bernoulli beam FEM, transverse point and uniform loads, SI."""
import math
import numpy as np


def solve(spec):
    L,E,I=(float(spec[k]) for k in ('length_m','young_pa','second_moment_m4'))
    n=spec['elements']; support=spec['support']; points=spec['point_loads']; w=float(spec.get('uniform_load_n_m',0))
    if not all(math.isfinite(x) and x>0 for x in (L,E,I)) or not math.isfinite(w) or type(n) is not int or not 1<=n<=100 or support not in ('simple','cantilever') or len(points)>20:
        raise ValueError('Invalid beam specification')
    nodes=set(np.linspace(0,L,n+1).tolist()); loads=[]
    for p in points:
        x,f=float(p['x_m']),float(p['force_n'])
        if not math.isfinite(x) or not math.isfinite(f) or not 0<=x<=L: raise ValueError('Invalid point load')
        nodes.add(x); loads.append((x,f))
    x=np.array(sorted(nodes)); count=len(x); K=np.zeros((2*count,2*count)); F=np.zeros(2*count)
    if min(np.diff(x))<L*1e-10: raise ValueError('Nearly coincident nodes')
    for i,h in enumerate(np.diff(x)):
        k=E*I/h**3*np.array([[12,6*h,-12,6*h],[6*h,4*h*h,-6*h,2*h*h],[-12,-6*h,12,-6*h],[6*h,2*h*h,-6*h,4*h*h]])
        K[2*i:2*i+4,2*i:2*i+4]+=k
        F[2*i:2*i+4]+=w*h/12*np.array([6,h,6,-h])
    for a,f in loads: F[2*np.searchsorted(x,a)]+=f
    fixed=[0,2*count-2] if support=='simple' else [0,1]
    free=np.setdiff1d(np.arange(2*count),fixed); u=np.zeros(2*count)
    u[free]=np.linalg.solve(K[np.ix_(free,free)],F[free]); reaction=K@u-F
    energy=float(.5*u@K@u); work=float(u@F)
    return {'nodes_m':x.tolist(),'displacement_m':u[::2].tolist(),'rotation_rad':u[1::2].tolist(),
            'support_reactions':[{'dof':int(i),'value':float(reaction[i])} for i in fixed],
            'max_free_residual_mixed_si':float(np.max(np.abs(reaction[free]))),'strain_energy_j':energy,
            'energy_error_j':abs(2*energy-work),'max_nodal_deflection_m':float(np.max(np.abs(u[::2])))}


def search(spec):
    if type(spec['elements']) is not int or not 1<=spec['elements']<=50: raise ValueError('Refinement requires 1..50 initial elements')
    a=solve(spec); b=solve({**spec,'elements':2*spec['elements']})
    return {'schema_version':1,'backend':{'numpy':np.__version__},'winner':b,'coarse':a,
            'deflection_refinement_m':abs(a['max_nodal_deflection_m']-b['max_nodal_deflection_m']),
            'limitations':['Linear Euler-Bernoulli beam elements, prismatic section, small displacement, nodal deflection peaks only. No 3D stress, shear deformation, contact or fatigue. Independent implementation but same beam assumptions as closed form.']}
