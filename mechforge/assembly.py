"""One-stage feedback using equivalent annular gears and solid shafts, SI."""
import copy
import itertools
import math
import numpy as np
from .compiler import compile_chain
from .drivetrain import gear_pair, stage_loads, positive
from .graph_search import evaluate
from .stage import search as stage_search
from .actuation import steady, startup
from .beam_fem import solve as beam_solve


def _cad_gear(props, teeth, bore, module, width, rho):
    """Mass and polar inertia of one gear from declared CAD properties (E036). No fallback: a gear
    with no matching entry is an error, so the annulus estimate is never mixed in silently."""
    hits = [p for p in props if p['teeth'] == teeth and abs(p['bore_m'] - bore) <= 1e-12 and abs(p['module_m'] - module) <= 1e-12
            and abs(p['width_m'] - width) <= 1e-12 and abs(p['density_kg_m3'] - rho) <= 1e-9]
    if len(hits) != 1:
        raise ValueError('No unique CAD gear properties for %d teeth, bore %g m' % (teeth, bore))
    return positive(hits[0]['mass_kg']), positive(hits[0]['polar_inertia_kg_m2']), hits[0]['source']


def attach(graph, pair, bore, geometry, gear_properties=None):
    g=copy.deepcopy(graph); stages=[j for j in g['joints'] if j['kind']=='angle_ratio']
    if len(stages)!=1: raise ValueError('Exactly one stage required')
    stage=stages[0]; rho=positive(geometry['density_kg_m3']); width=positive(geometry['gear_width_m']); length=positive(geometry['shaft_length_m']); d=positive(bore)
    byid={b['id']:b for b in g['bodies']}; props=[]
    for i,name in enumerate((stage['a'],stage['b'])):
        b=byid[name]; pivot=next(j for j in g['joints'] if j['kind']=='revolute' and j['a']=='ground' and j['b']==name)
        if b['pose'][2]!=0: raise ValueError('Expected zero shaft angle at assembly')
        if i==0:
            pivot['anchor_a_m']=[-pair['center_distance_m'],0.]; b['pose']=[-pair['center_distance_m'],0.,0.]
        R=pair['pitch_radius_m'][i]; r=d/2
        if r>=R: raise ValueError('Invalid annulus')
        if gear_properties is None:
            mg=rho*math.pi*(R*R-r*r)*width; Ig=.5*mg*(R*R+r*r); source='equivalent pitch-radius annulus'
        else:
            mg,Ig,source=_cad_gear(gear_properties,pair['teeth'][i],d,pair['module_m'],width,rho)
        ms=rho*math.pi*r*r*length; Is=.5*ms*r*r
        old_m=0. if i==0 else b['mass_kg']; old_I=0. if i==0 else b['inertia_kg_m2']
        old=np.array(b['pose'][:2]); center=np.array(pivot['anchor_a_m']); total=old_m+mg+ms
        new=(old_m*old+(mg+ms)*center)/total; shift=new-old
        b['mass_kg']=total; b['inertia_kg_m2']=old_I+old_m*float(np.dot(old-new,old-new))+Ig+Is+(mg+ms)*float(np.dot(center-new,center-new)); b['pose']=[*new.tolist(),0.]
        for j in g['joints']:
            if j['kind']=='angle_ratio': continue
            for side in ('a','b'):
                if j[side]==name: j['anchor_'+side+'_m']=(np.array(j['anchor_'+side+'_m'])-shift).tolist()
        props.append({'body':name,'gear_source':source,'gear_mass_kg':mg,'shaft_mass_kg':ms,'combined_mass_kg':total,'combined_inertia_kg_m2':b['inertia_kg_m2']})
    return g,props


def search(spec):
    if type(spec['schema_version']) is not int or spec['schema_version']!=1: raise ValueError('Unsupported assembly schema')
    base=spec['compiler']; n=base['samples']; cases=base['cases']; ratios=spec['ratios']; gear=spec['gear']; diameters=spec['diameters_m']
    if len(ratios)!=1 or type(ratios[0]) is not int or not -4<=ratios[0]<=-2 or type(n) is not int or not 72<=n<=180 or not 1<=len(cases)<=4: raise ValueError('One negative integer ratio and bounded cases required')
    grid=[gear['modules_m'],gear['driven_teeth'],diameters]
    if not all(grid) or math.prod(map(len,grid))>12: raise ValueError('Assembly candidate budget exceeded')
    case=next((c for c in cases if c['id']==spec['startup_case']),None)
    if case is None: raise ValueError('Unknown startup case')
    initial,_,_=compile_chain(spec['radius_m'],spec['rod_m'],ratios,base['geometry']); rows=[]
    samples=2*n*abs(ratios[0]); output={'body':'slider','axis_world':[1,0]}
    for module,z,d in itertools.product(*grid):
        row={'module_m':module,'driven_teeth':z,'bore_m':d}
        try:
            pair=gear_pair(ratios[0],z,module); graph,props=attach(initial,pair,d,spec['geometry'],spec.get('gear_properties')); row['properties']=props
            result=evaluate(graph,output,cases,samples); row['operating']=result
            if result['failures']: rows.append({**row,'failures':result['failures']}); continue
            stage=stage_loads(graph,cases,samples)[0]
            local=stage_search(dict(schema_version=1,stage=stage,gear={**gear,'modules_m':[module],'driven_teeth':[z]},shaft=spec['shaft'],diameters_m=[d]))
            row['stage']=local['candidates'][0]
            if local['winner'] is None: rows.append({**row,'failures':row['stage']['failures']}); continue
            row['steady']=steady(graph,cases,samples,spec['motor']); failures=[c['id']+':'+f for c in row['steady'] for f in c['failures']]
            if failures: rows.append({**row,'failures':failures}); continue
            row['mechanism']=graph; row['failures']=[]; row['startup_status']='not_evaluated'; rows.append(row)
        except (ValueError,np.linalg.LinAlgError) as exc: rows.append({**row,'failures':['solver_or_geometry'],'error':str(exc)})
    passing=sorted((r for r in rows if not r['failures']),key=lambda r:(r['operating']['moving_mass_kg'],r['stage']['gear']['center_distance_m']))
    winner=None
    for row in passing:
        row['startup_status']='evaluated'
        try: row['startup']=startup(row['mechanism'],case,spec['motor'],spec['startup'])
        except (ValueError,np.linalg.LinAlgError) as exc: row['failures']=['startup_solver']; row['error']=str(exc); continue
        row['failures']=row['startup']['failures']
        if row['failures']: continue
        p=row['stage']['gear']; force=math.hypot(p['factored_tangential_force_n'],p['factored_radial_force_n']); d=row['bore_m']; checks=[]
        for s in row['stage']['shafts']:
            support=spec['shaft'][s['side']]; L=support['span_m']; f=beam_solve(dict(length_m=L,young_pa=support['young_pa'],second_moment_m4=math.pi*d**4/64,elements=8,support='simple',point_loads=[dict(x_m=L/2,force_n=-force)]))
            error=abs(f['max_nodal_deflection_m']-s['peak_deflection_m']); checks.append({'side':s['side'],'fem_deflection_m':f['max_nodal_deflection_m'],'difference_m':error})
        row['beam_crosscheck']=checks
        if any(c['difference_m']>1e-9 for c in checks): row['failures']=['beam_crosscheck']; continue
        winner=row; break
    gears='gear masses and polar inertias from the declared CAD properties (gear_properties)' if spec.get('gear_properties') is not None else 'equivalent pitch-radius annuli'
    return {'schema_version':1,'backend':{'numpy':np.__version__},'candidates':rows,'winner':winner,
            'limitations':['One ideal external ratio, '+gears+' and uniform shafts, no teeth, bearings, contact or fits. Inertia and center distance feed back; shaft loads include only factored mesh envelope, not all linkage reactions or startup loads.','Single prescribed startup case, sampled peaks, assumed motor and material, beam FEM shares Euler-Bernoulli assumptions. No full assembly or manufacturing validation.']}
