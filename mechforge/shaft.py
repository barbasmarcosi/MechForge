"""Static, simply supported solid circular shaft, radial point loads and torques (SI)."""
import math
import numpy as np
from .drivetrain import positive


def evaluate(spec, diameter):
    d=positive(diameter); L=positive(spec['span_m']); E=positive(spec['young_pa']); rpm=positive(spec['rpm']); life=positive(spec['life_hours']); loads=spec['radial_loads']; torques=spec['torques']
    if not 1<=len(loads)<=20 or not 2<=len(torques)<=20: raise ValueError('Invalid load count')
    def position(row):
        x=row['x_m']
        if type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=L: raise ValueError('Invalid load position')
        return x
    radial=[]; twisting=[]
    for row in loads:
        f=np.array(row['force_n'],dtype=float)
        if f.shape!=(2,) or not np.isfinite(f).all(): raise ValueError('Invalid radial force')
        radial.append((position(row),f))
    for row in torques:
        t=row['torque_nm']
        if type(t) not in (int,float) or not math.isfinite(t): raise ValueError('Invalid torque')
        twisting.append((position(row),t))
    if abs(sum(t for _,t in twisting))>1e-10*max(1.,sum(abs(t) for _,t in twisting)): raise ValueError('Applied torques must balance')
    rb=-sum((x*f for x,f in radial),np.zeros(2))/L; ra=-sum((f for _,f in radial),np.zeros(2))-rb
    nodes=sorted({0.,L,*[x for x,_ in radial],*[x for x,_ in twisting]})
    peak_m=peak_t=peak_vm=0.
    for x in nodes:
        moment=float(np.linalg.norm(ra*x+sum(((x-a)*f for a,f in radial if a<=x),np.zeros(2))))
        for left in (True,False):
            torque=abs(sum(t for a,t in twisting if a<x or (a==x and not left)))
            bending=32*moment/(math.pi*d**3); shear=16*torque/(math.pi*d**3)
            peak_m=max(peak_m,moment); peak_t=max(peak_t,torque); peak_vm=max(peak_vm,math.hypot(bending,math.sqrt(3)*shear))
    I=math.pi*d**4/64
    def deflection(x):
        y=np.zeros(2)
        for a,f in radial:
            b=L-a
            if x<=a: k=b*x*(L*L-b*b-x*x)/(6*L*E*I)
            else: k=a*(L-x)*(L*L-a*a-(L-x)**2)/(6*L*E*I)
            y+=k*f
        return float(np.linalg.norm(y))
    n=spec['samples']
    if type(n) is not int or not 20<=n<=2000: raise ValueError('Invalid deflection sample budget')
    peak_y=max(deflection(float(x)) for x in np.linspace(0,L,n+1))
    refined=max(deflection(float(x)) for x in np.linspace(0,L,2*n+1))
    support=[float(np.linalg.norm(v)) for v in (ra,rb)]
    # Ball-bearing basic rating life, constant radial load only; no axial force.
    rating=[p*(life*60*rpm/1e6)**(1/3) for p in support]
    return dict(diameter_m=d,support_reactions_n=[ra.tolist(),rb.tolist()],support_loads_n=support,peak_bending_nm=peak_m,peak_torsion_nm=peak_t,
                peak_von_mises_pa=peak_vm,peak_deflection_m=refined,deflection_refinement_m=abs(refined-peak_y),required_ball_bearing_C_n=rating)


def search(spec):
    if type(spec['schema_version']) is not int or spec['schema_version']!=1: raise ValueError('Unsupported shaft schema')
    limits=spec['limits']
    for k in ('max_von_mises_pa','max_deflection_m','max_refinement_m'): positive(limits[k])
    options=spec['diameters_m']
    if not options or len(options)>30 or len(set(options))!=len(options): raise ValueError('Invalid diameter options')
    rows=[]
    for d in sorted(options):
        m=evaluate(spec,d); failures=[]
        if m['peak_von_mises_pa']>limits['max_von_mises_pa']: failures.append('nominal_stress')
        if m['peak_deflection_m']>limits['max_deflection_m']: failures.append('deflection')
        if m['deflection_refinement_m']>limits['max_refinement_m']: failures.append('deflection_refinement')
        rows.append({**m,'failures':failures})
    return {'schema_version':1,'backend':{'numpy':np.__version__},'spec':spec,'candidates':rows,'winner':next((r for r in rows if not r['failures']),None),
            'limitations':['Independent static beam screen: uniform solid circular shaft, ideal simple supports, radial point loads and balanced torques only. Nominal bending/torsion stress, no fatigue, shoulders, keys, stress concentrations, axial forces, weight, critical speed, material verification or safety certification.','Deflection sampled and refined, not certified continuous bound. Basic ball-bearing C requirement assumes constant radial load at given speed and target L10 life, no actual bearing rating or lubrication. Not an assembled drivetrain check.']}
