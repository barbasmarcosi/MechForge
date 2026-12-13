"""E043: load feedback from the CAD-mass assembly into the shaft screen (SI).

The planar graph models the gear stage as an ideal angular ratio, which carries a pure torque and no
mesh force. This module rebuilds the real mesh force from the ratio multiplier and puts it back on
both gear bodies, so each shaft sees what the whole mechanism applies to it: mesh force, crank pin
reaction from the rod, gravity and inertia (d'Alembert). That load replaces the mesh-only envelope
the stage screen uses, under the same limits and service factor.

Geometry convention (from assembly.attach): driven gear centre at the world origin, driver centre at
(-a, 0). The mesh force is applied at the pitch point (-R_b, 0) along the line of action at the
pressure angle; its separating component always pushes the driven gear towards +x.
"""
import math
import numpy as np
from .assembly import attach
from .compiler import compile_chain
from .drivetrain import gear_pair, positive, stage_loads
from .planar import Mechanism, rot
from .shaft import evaluate as shaft_evaluate
from .stage import search as stage_search
from .actuation import steady, startup


def _offsets(graph):
    out=[]; k=0
    for j in graph['joints']:
        out.append(k); k+=2 if j['kind'] in ('revolute','prismatic') else 1
    return out


def _layout(graph):
    joints=graph['joints']; off=_offsets(graph)
    ratio=[i for i,j in enumerate(joints) if j['kind']=='angle_ratio']
    if len(ratio)!=1: raise ValueError('Exactly one angular stage required')
    stage=joints[ratio[0]]; pivots={}
    for name in (stage['a'],stage['b']):
        hits=[i for i,j in enumerate(joints) if j['kind']=='revolute' and j['a']=='ground' and j['b']==name]
        if len(hits)!=1: raise ValueError('Each gear body needs exactly one ground pivot')
        pivots[name]=hits[0]
    return stage,off[ratio[0]],{n:(i,off[i]) for n,i in pivots.items()}


def mesh_force(lam_k, pair):
    """Force on the driven gear (world x, y) from the ratio multiplier lam_k = torque on the driven body."""
    rb=pair['pitch_radius_m'][1]; fy=-lam_k/rb; fx=abs(fy)*math.tan(math.radians(pair['pressure_angle_deg']))
    return np.array([fx,fy])


def resolve(m, graph, pair, q, a, force, lam):
    """Per-sample loads on both gear shafts and an equilibrium residual of the rebuilt loads."""
    stage,k,pivots=_layout(graph); joints=graph['joints']
    lam_k=float(lam[k]); fb=mesh_force(lam_k,pair); contact=np.array([-pair['pitch_radius_m'][1],0.])
    out={}; residual=0.; scale=max(1.,float(np.max(np.abs(force))),float(np.max(np.abs(lam))))
    J=m.equations(q,0.)[1]; generalized=J.T@lam  # all ideal constraint forces, driver row included
    for side,name,fmesh,torque in (('driver',stage['a'],-fb,-stage['ratio']*lam_k),('driven',stage['b'],fb,lam_k)):
        i=m.index[name]; ji,o=pivots[name]; reaction_ideal=np.array(lam[o:o+2])
        bearing=reaction_ideal-fmesh  # real force from ground on the body once the mesh carries force
        load=-bearing                 # everything else on the shaft (mesh, pin, gravity, inertia)
        # Rebuild the body balance with the real mesh force in place of the pure ratio torque.
        others=generalized[i:i+3].copy()
        row_ratio=np.zeros(3); row_ratio[2]=lam_k if side=='driven' else -stage['ratio']*lam_k
        row_pivot=np.zeros(3)
        x,t,_,_,_=m.frame(name,q,np.zeros(m.n))
        anchor=np.array(joints[ji]['anchor_b_m'])
        r_pivot=rot(t)@anchor; pivot_world=np.array(x)+r_pivot
        row_pivot[:2]=reaction_ideal; row_pivot[2]=r_pivot[0]*reaction_ideal[1]-r_pivot[1]*reaction_ideal[0]
        rest=others-row_ratio-row_pivot  # other joints (rod pin) and the driver row on drive_0
        r_c=contact-np.array(x)  # the pitch point is the contact for both gears
        real=np.zeros(3)
        real[:2]=bearing+fmesh; real[2]=(r_pivot[0]*bearing[1]-r_pivot[1]*bearing[0])+(r_c[0]*fmesh[1]-r_c[1]*fmesh[0])
        balance=real+rest+force[i:i+3]-m.mass[i:i+3]*np.array(a[i:i+3])
        residual=max(residual,float(np.max(np.abs(balance)))/scale)
        out[side]={'load_n':load.tolist(),'torque_nm':float(torque),'bearing_total_n':float(np.linalg.norm(bearing)),
                   'mesh_force_n':float(np.linalg.norm(fmesh)),'pivot_world_m':pivot_world.tolist()}
    return out,residual,lam_k


def _sample_loads(m, graph, pair, rows, force_of, lam_of):
    samples=[]; residual=0.
    for r in rows:
        q=np.array(r['q']); a=np.array(r['a']); f=force_of(r); lam=lam_of(r,q,a,f)
        loads,res,lam_k=resolve(m,graph,pair,q,a,f,lam); residual=max(residual,res); samples.append(loads)
    return samples,residual


def _forces(m):
    f=m.external.copy()
    for i in range(0,m.n,3): f[i:i+2]+=m.mass[i]*m.gravity
    return f


def steady_loads(graph, pair, cases, samples):
    out=[]
    for c in cases:
        m=Mechanism({**graph,'loads':c['loads']}); sim=m.simulate(c['rpm'],samples); f=_forces(m)
        rows,res=_sample_loads(m,graph,pair,sim['rows'],lambda r:f,lambda r,q,a,f:np.array(r['constraint_multipliers']))
        out.append({'id':c['id'],'rows':rows,'equilibrium_residual':res})
    return out


def startup_loads(graph, pair, case, motor, spec):
    """Rebuild multipliers along the refined startup trajectory: J^T lam = M a - F, driver row last.
    The motor rotor inertia is added to the driver body exactly as actuation.startup does."""
    run=startup(graph,case,motor,spec)
    bodies=[{**b,'inertia_kg_m2':b['inertia_kg_m2']+(motor['rotor_inertia_kg_m2'] if b['id']==graph['driver_body'] else 0.)} for b in graph['bodies']]
    g={**graph,'bodies':bodies,'loads':case['loads']}; m=Mechanism(g); f=_forces(m); torque_err=0.
    def lam_of(r,q,a,f):
        nonlocal torque_err
        _,J,_=m.equations(q,r['theta_rad']); lam=np.linalg.solve(J.T,m.mass*a-f)
        torque_err=max(torque_err,abs(float(lam[-1])-r['applied_torque_nm'])/max(1e-12,abs(r['applied_torque_nm']),1e-3))
        return lam
    rows,res=_sample_loads(m,graph,pair,run['trajectory'],lambda r:f,lam_of)
    return {'id':case['id'],'rows':rows,'equilibrium_residual':res,'driver_torque_relative_error':torque_err,'startup_failures':run['failures']}


def shaft_check(rows_by_set, side, support, d, sf, rpm):
    """Envelope (gate): peak factored load magnitude with peak factored torque, centred load as in the
    stage screen. Per-sample (report only): each sample's own load and torque."""
    span=positive(support['span_m']); c=span/2; base={**support,'rpm':rpm}
    def run(load,torque):
        return shaft_evaluate({**base,'radial_loads':[{'x_m':c,'force_n':load}],'torques':[{'x_m':0.,'torque_nm':torque},{'x_m':c,'torque_nm':-torque}]},d)
    loads=[np.array(r[side]['load_n'])*sf for rows in rows_by_set for r in rows]
    torques=[r[side]['torque_nm']*sf for rows in rows_by_set for r in rows]
    peak_f=max(float(np.linalg.norm(x)) for x in loads); peak_t=max(abs(t) for t in torques)
    env=run([peak_f,0.],peak_t); per=[run(x.tolist(),t) for x,t in zip(loads,torques)]
    lim=support['limits']; failures=[]
    if env['peak_von_mises_pa']>lim['max_von_mises_pa']: failures.append('nominal_stress')
    if env['peak_deflection_m']>lim['max_deflection_m']: failures.append('deflection')
    if env['deflection_refinement_m']>lim['max_refinement_m']: failures.append('deflection_refinement')
    return {'side':side,'factored_peak_load_n':peak_f,'factored_peak_torque_nm':peak_t,
            'envelope':{k:env[k] for k in ('peak_von_mises_pa','peak_deflection_m','deflection_refinement_m','support_loads_n','peak_bending_nm','peak_torsion_nm')},
            'per_sample_max':{'peak_von_mises_pa':max(p['peak_von_mises_pa'] for p in per),'peak_deflection_m':max(p['peak_deflection_m'] for p in per),
                              'support_load_n':max(max(p['support_loads_n']) for p in per)},'failures':failures}


def search(spec):
    if type(spec['schema_version']) is not int or spec['schema_version']!=1: raise ValueError('Unsupported load feedback schema')
    if spec.get('gear_properties') is None: raise ValueError('CAD gear properties are required')
    base=spec['compiler']; n=base['samples']; cases=base['cases']; ratio=spec['ratios'][0]; gear=spec['gear']
    if len(spec['ratios'])!=1 or len(gear['modules_m'])!=1 or len(gear['driven_teeth'])!=1: raise ValueError('One stage geometry only')
    if not 1<=len(spec['diameters_m'])<=6: raise ValueError('Bore budget exceeded')
    tol=positive(spec['max_equilibrium_residual']); sf=positive(gear['service_factor'])
    case=next((c for c in cases if c['id']==spec['startup_case']),None)
    if case is None: raise ValueError('Unknown startup case')
    initial,_,_=compile_chain(spec['radius_m'],spec['rod_m'],[ratio],base['geometry']); samples=2*n*abs(ratio)
    pair=gear_pair(ratio,gear['driven_teeth'][0],gear['modules_m'][0]); rows=[]
    for d in sorted(spec['diameters_m']):
        row={'bore_m':d}
        try:
            graph,props=attach(initial,pair,d,spec['geometry'],spec['gear_properties']); row['properties']=props
        except ValueError as exc:
            rows.append({**row,'failures':['cad_or_geometry'],'error':str(exc)}); continue
        st=stage_loads(graph,cases,samples)[0]
        local=stage_search(dict(schema_version=1,stage=st,gear={**gear,'bore_m':d},shaft=spec['shaft'],diameters_m=[d]))['candidates'][0]
        row['screen']={'failures':local['failures'],'gear_failures':local['gear']['failures'],
                       'shafts':[{k:s[k] for k in ('side','peak_von_mises_pa','peak_deflection_m','support_loads_n','failures')} for s in local.get('shafts',[])],
                       'factored_mesh_force_n':math.hypot(local['gear']['factored_tangential_force_n'],local['gear']['factored_radial_force_n'])}
        failures=['gear:'+f for f in local['gear']['failures']]
        row['motor_steady']=steady(graph,cases,samples,spec['motor']); failures+=[c['id']+':'+f for c in row['motor_steady'] for f in c['failures']]
        sl=steady_loads(graph,pair,cases,samples); su=startup_loads(graph,pair,case,spec['motor'],spec['startup'])
        failures+=['startup:'+f for f in su['startup_failures']]
        res=max([s['equilibrium_residual'] for s in sl]+[su['equilibrium_residual']])
        row['equilibrium']={'max_relative_residual':res,'startup_driver_torque_relative_error':su['driver_torque_relative_error']}
        if res>tol or su['driver_torque_relative_error']>tol: failures.append('equilibrium_check')
        rpm=max(c['rpm'] for c in cases)*abs(ratio)
        checks=[]
        for side in ('driver','driven'):
            sets=[s['rows'] for s in sl]+[su['rows']]
            ch=shaft_check(sets,side,spec['shaft'][side],d,sf,rpm/abs(ratio) if side=='driver' else rpm)
            ch['steady_only']=shaft_check([s['rows'] for s in sl],side,spec['shaft'][side],d,sf,rpm)['factored_peak_load_n']
            ch['startup_only']=shaft_check([su['rows']],side,spec['shaft'][side],d,sf,rpm)['factored_peak_load_n']
            checks.append(ch); failures+=[side+':'+f for f in ch['failures']]
        row['feedback_shafts']=checks; row['failures']=failures; rows.append(row)
    winner=next((r for r in rows if not r['failures']),None)
    ok=all(r.get('equilibrium',{}).get('max_relative_residual',0)<=tol for r in rows)
    return {'schema_version':1,'backend':{'numpy':np.__version__},'candidates':rows,'winner':winner,
            'summary':{'status':('candidate_found' if winner else 'no_candidate') if ok else 'equilibrium_failed','winner_bore_m':winner['bore_m'] if winner else None,
                       'screen_pass_bores_m':[r['bore_m'] for r in rows if 'screen' in r and not r['screen']['failures']]},
            'limitations':['Mesh force rebuilt at the pitch point from the ideal ratio multiplier, ideal involute line of action, no friction, tooth compliance or contact-ratio load sharing.',
                           'Shaft load = everything on the gear body except its ground pivot, applied as one coplanar load at mid-span; the axial layout (gear and crank positions along the shaft, bearing spacing) is not defined, and an overhung crank would load the shaft more.',
                           'Same service factor, limits and nominal static stress as the stage screen; no fatigue, stress concentration, keys or bearing catalog ratings. Gear masses from CAD; shafts are uniform cylinders.']}
