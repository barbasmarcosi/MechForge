"""Bounded requirements-to-design search; ideal planar plates and pins, SI dynamics."""
import argparse
import json
import math
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

import cadquery as cq
import numpy as np
from .fourbar import Design
from .verify import exact_metrics
from .dynamics import state

LINKS = ((0, 1), (0, 2), (2, 3), (1, 3))  # O,G,A,B; ground, crank, coupler, rocker
PINS = ((0, 1), (0, 3), (1, 2), (2, 3))  # incident plate indices per joint


def positive(x):
    if not math.isfinite(x) or x <= 0:
        raise ValueError('Expected positive finite value')
    return x


@lru_cache(maxsize=256)
def plate(length, width, thick, hole, density):
    for x in (length, width, thick, hole, density): positive(x)
    if hole >= min(width, length): raise ValueError('Invalid hole geometry')
    solid = (cq.Workplane('XY').slot2D(length+width, width).extrude(thick)
             .faces('>Z').workplane().pushPoints([(-length/2, 0), (length/2, 0)]).hole(hole).val())
    center = solid.Center()
    volume = solid.Volume()
    expected = (length*width+math.pi*width**2/4-math.pi*hole**2/2)*thick
    if not solid.isValid() or abs(volume-expected)>1e-6*expected or max(abs(center.x),abs(center.y),abs(center.z-thick/2))>1e-6:
        raise RuntimeError('CAD volume or symmetry mismatch')
    return {'mass_kg':volume*density*1e-9,
            'inertia_kg_m2':solid.matrixOfInertia(solid)[2][2]*density*1e-15,
            'volume_mm3':volume}, solid


def geometry(d, theta):
    a,b,_,_=d.pose(theta)
    return np.array([(0,0),(d.ground,0),a,b])


def distance_to_segment(p,a,b):
    v=b-a
    return float(np.linalg.norm(p-a-v*np.clip(np.dot(p-a,v)/np.dot(v,v),0,1)))


def clearance(d,width,pin,gap,thick,n):
    # Conservative capsule envelope: disregard nonincident plate holes.
    # Pin spans include both incident plates; plates separated axially by gap.
    def overlaps(i,j): return max(i[0],j[0])<=min(i[1],j[1])
    spans=[(min(p),max(p)) for p in PINS]
    checks=[(i,k) for i,span in enumerate(spans) for k in range(4) if k not in PINS[i] and overlaps(span,(k,k))]
    pairs=[(i,j) for i,j in combinations(range(4),2) if overlaps(spans[i],spans[j])]
    minimum=math.inf
    for i in range(n):
        pts=geometry(d,2*math.pi*i/n)
        for j,k in checks:
            a,b=LINKS[k]
            minimum=min(minimum,distance_to_segment(pts[j],pts[a],pts[b])-(width+pin)/2)
        for j,k in pairs:
            minimum=min(minimum,float(np.linalg.norm(pts[j]-pts[k]))-pin)
    # Each moving joint speed per radian <= crank/sin(min transmission angle).
    # Distance to moving segment is 2*vmax-Lipschitz by Hausdorff distance.
    mu=math.radians(exact_metrics(d)['min_transmission_deg'])
    lower=minimum-2*d.crank/math.sin(mu)*math.pi/n
    return {'sampled_mm':minimum,'continuous_lower_mm':lower,'samples':n}


def evaluate(d,width,thick,spec,n):
    hole=spec['hole_mm']; pin=spec['pin_mm']; gap=spec['gap_mm']; density=spec['density_kg_m3']
    props=[plate(length,width,thick,hole,density)[0] for length in (d.ground,d.crank,d.coupler,d.rocker)]
    masses=[p['mass_kg'] for p in props[1:]]; inertias=[p['inertia_kg_m2'] for p in props[1:]]
    omega=spec['rpm']*2*math.pi/60
    rows=[]
    for i in range(n):
        theta=2*math.pi*i/n
        rows.append(state(d,theta,omega,masses,spec['gravity_m_s2'],spec['rocker_damping_nms'],inertias,spec['rocker_load_nm']))
    torque=max(abs(r['input_torque_nm']) for r in rows)
    joint=max(max(r['joint_forces_n'].values()) for r in rows)
    # Nominal bearing and single-shear screening only; not pin bending or fatigue.
    bearing=joint/(pin*thick); shear=joint/(math.pi*pin**2/4)
    c=clearance(d,width,pin,gap,thick,n)
    metrics={'moving_plate_mass_kg':sum(masses),'plate_properties':props,'peak_torque_nm':torque,
             'peak_joint_n':joint,'nominal_bearing_mpa':bearing,'nominal_pin_shear_mpa':shear,'clearance':c,
             'max_power_error_w':max(abs(r['energy_rate_w']-r['external_power_w']) for r in rows)}
    limits=spec['limits']; failures=[]
    for key in ('peak_torque_nm','nominal_bearing_mpa','nominal_pin_shear_mpa'):
        if metrics[key]>limits[key]: failures.append(key)
    if c['continuous_lower_mm']<limits['clearance_mm']: failures.append('clearance_mm')
    if metrics['max_power_error_w']>1e-9: failures.append('power_balance')
    return {'design_mm':d.__dict__,'width_mm':width,'thickness_mm':thick,**metrics,'failures':failures}


def search(spec):
    for k in ('hole_mm','pin_mm','gap_mm','density_kg_m3','rpm'): positive(spec[k])
    if spec['pin_mm']>=spec['hole_mm']: raise ValueError('Pin needs positive diametral clearance')
    for k in ('gravity_m_s2','rocker_damping_nms','rocker_load_nm'):
        if not math.isfinite(spec[k]) or (k!='rocker_load_nm' and spec[k]<0): raise ValueError('Invalid load')
    for k in ('peak_torque_nm','nominal_bearing_mpa','nominal_pin_shear_mpa','clearance_mm'): positive(spec['limits'][k])
    n=spec['samples']; k=spec['kinematics']
    if type(n) is not int or not 72<=n<=1440: raise ValueError('samples must be 72..1440')
    options=[k['crank_options_mm'],k['coupler_options_mm'],k['rocker_options_mm'],spec['width_options_mm'],spec['thickness_options_mm']]
    if not all(options) or math.prod(map(len,options))>2000: raise ValueError('Empty or excessive grid')
    if not (0<k['target_sweep_deg']<180 and 0<=k['tolerance_deg']<180 and 0<k['min_transmission_deg']<=90): raise ValueError('Invalid kinematic constraints')
    rows=[]
    for c,p,r,w,t in product(*options):
        d=Design(k['ground_mm'],c,p,r)
        row={'design_mm':d.__dict__,'width_mm':w,'thickness_mm':t}
        try: m=exact_metrics(d)
        except ValueError: rows.append({**row,'failures':['kinematic_domain']}); continue
        if abs(m['rocker_sweep_deg']-k['target_sweep_deg'])>k['tolerance_deg'] or m['min_transmission_deg']<k['min_transmission_deg']:
            rows.append({**row,'failures':['kinematic_requirements']}); continue
        if spec['hole_mm']>=min(c,p,r,k['ground_mm'],w) or t<=0:
            rows.append({**row,'failures':['plate_geometry']}); continue
        rows.append({**evaluate(d,w,t,spec,n),'kinematics':m})
    accepted=sorted((r for r in rows if not r['failures']),key=lambda r:(r['moving_plate_mass_kg'],r['peak_torque_nm']))
    winner=None
    for candidate in accepted:
        refined=evaluate(Design(**candidate['design_mm']),candidate['width_mm'],candidate['thickness_mm'],spec,2*n)
        candidate['refinement']=refined
        if not refined['failures']: winner=refined; break
    return {'schema_version':1,'spec':spec,'backend':{'cadquery':cq.__version__,'numpy':np.__version__},'examined':len(rows),'coarse_accepted':len(accepted),'winner':winner,'candidates':rows,
            'limitations':['Finite grid, mass-minimizing ranking among coarse passes; only selected candidates refined. Dynamic peaks sampled, not bounded.', 'Uniform plates, ideal joints; pin mass and spacers/retainers omitted. Pin clearance bound applies to modeled capsules/cylinders only; no tolerances, fatigue, bending, FEM, motor or safety certification.']}


def export_winner(result,output):
    w=result['winner']; s=result['spec']
    if w is None: raise ValueError('No accepted design')
    d=Design(**w['design_mm']); width=w['width_mm']; thick=w['thickness_mm']; gap=s['gap_mm']; pts=geometry(d,0)
    output=Path(output); output.mkdir(parents=True,exist_ok=True); solids=[]
    for i,(a,b) in enumerate(LINKS):
        p,q=pts[a],pts[b]; v=q-p
        _,solid=plate(float(np.linalg.norm(v)),width,thick,s['hole_mm'],s['density_kg_m3'])
        x,y=(p+q)/2
        solids.append(solid.rotate((0,0,0),(0,0,1),math.degrees(math.atan2(v[1],v[0]))).translate((float(x),float(y),i*(thick+gap))))
    for (x,y),(a,b) in zip(pts,PINS):
        lo=min(a,b)*(thick+gap); hi=max(a,b)*(thick+gap)+thick
        solids.append(cq.Solid.makeCylinder(s['pin_mm']/2,hi-lo,cq.Vector(float(x),float(y),lo)))
    for a,b in combinations(solids,2):
        if a.intersect(b).Volume()>1e-6: raise RuntimeError('Unexpected solid overlap at export pose')
    compound=cq.Compound.makeCompound(solids); path=output/'assembly.step'; cq.exporters.export(compound,str(path))
    loaded=cq.importers.importStep(str(path)).val()
    if len(loaded.Solids())!=8 or not loaded.isValid() or abs(loaded.Volume()-compound.Volume())>1e-5*compound.Volume(): raise RuntimeError('STEP roundtrip mismatch')
    return {'solids':8,'volume_mm3':loaded.Volume(),'pose_deg':0,'path':str(path)}


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('spec',type=Path); p.add_argument('--output',type=Path,required=True); p.add_argument('--cad',type=Path); a=p.parse_args()
    result=search(json.loads(a.spec.read_text()))
    if a.cad and result['winner']: result['step']=export_winner(result,a.cad)
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
