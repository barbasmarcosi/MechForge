"""Bounded composition of rotary-to-linear mechanisms; CAD mass proxies, SI units."""
import itertools
import math
from functools import lru_cache
from pathlib import Path
import numpy as np
from .graph_search import evaluate, METRICS

GEOMETRY_FIELDS = frozenset({'density_kg_m3', 'link_width_m', 'link_thickness_m', 'hole_m',
                            'slider_width_m', 'slider_height_m', 'slider_thickness_m', 'slot_width_m',
                            'slot_margin_m', 'rotor_radius_m', 'rotor_thickness_m', 'shaft_spacing_m'})


def positive(x):
    if type(x) not in (int,float) or not math.isfinite(x) or x<=0:
        raise ValueError('Expected positive finite number')
    return x


@lru_cache(maxsize=256)
def part(kind,length,width,height,thickness,opening,density):
    import cadquery as cq
    L,W,H,T,D=(1000*x for x in (length,width,height,thickness,opening))
    if kind=='link':
        if D>=min(L,W): raise ValueError('Invalid link holes')
        shape=(cq.Workplane('XY').slot2D(L+W,W).extrude(T).faces('>Z').workplane()
               .pushPoints([(-L/2,0),(L/2,0)]).hole(D).val().translate((0,0,-T/2)))
    elif kind=='rotor':
        shape=cq.Workplane('XY').circle(L).extrude(T).val().translate((0,0,-T/2))
    elif kind=='slider':
        shape=cq.Workplane('XY').box(W,H,T).val()
    elif kind=='yoke':
        if D>=W or L>=H: raise ValueError('Invalid yoke slot')
        shape=cq.Workplane('XY').box(W,H,T).faces('>Z').workplane().rect(D,L).cutThruAll().val()
    else: raise ValueError('Unknown geometry')
    center=shape.Center(); volume=shape.Volume(); inertia=shape.matrixOfInertia(shape)[2][2]
    if not shape.isValid() or max(abs(center.x),abs(center.y),abs(center.z))>1e-6 or volume<=0 or inertia<=0:
        raise RuntimeError('Invalid CAD mass proxy')
    return {'mass_kg':volume*density*1e-9,'inertia_kg_m2':inertia*density*1e-15,'volume_mm3':volume},shape


def compile_chain(radius,rod,ratios,geometry):
    r=positive(radius); g=geometry; bodies=[]; joints=[]; shapes={}; properties={}
    for k in sorted(GEOMETRY_FIELDS): positive(g[k])
    if len(ratios)>2 or any(type(k) is not int or not 2<=abs(k)<=4 for k in ratios): raise ValueError('Unsupported stage ratio')
    density=g['density_kg_m3']; lw=g['link_width_m']; lt=g['link_thickness_m']; hole=g['hole_m']; sw=g['slider_width_m']; sh=g['slider_height_m']; st=g['slider_thickness_m']; slot=g['slot_width_m']
    def add(name,pose,kind,L,W,H,T,D):
        props,shape=part(kind,L,W,H,T,D,density)
        bodies.append(dict(id=name,pose=pose,mass_kg=props['mass_kg'],inertia_kg_m2=props['inertia_kg_m2']))
        properties[name]={'geometry':kind,**props}; shapes[name]=shape
    def rev(a,b,pa,pb): joints.append(dict(kind='revolute',a=a,b=b,anchor_a_m=pa,anchor_b_m=pb))
    shafts=[]
    for i in range(len(ratios)):
        name=f'drive_{i}'; x=-(len(ratios)-i)*g['shaft_spacing_m']; shafts.append(name)
        add(name,[x,0,0],'rotor',g['rotor_radius_m'],0,0,g['rotor_thickness_m'],0); rev('ground',name,[x,0],[0,0])
    add('crank',[r/2,0,0],'link',r,lw,0,lt,hole); rev('ground','crank',[0,0],[-r/2,0]); shafts.append('crank')
    for a,b,k in zip(shafts,shafts[1:],ratios): joints.append(dict(kind='angle_ratio',a=a,b=b,ratio=k,offset_rad=0.))
    if rod is None:
        length=2*r+slot
        add('slider',[r,0,0],'yoke',length,sw,length+2*g['slot_margin_m'],st,slot)
        joints.append(dict(kind='point_on_line',a='slider',b='crank',anchor_a_m=[0,0],anchor_b_m=[r/2,0],axis_a=[0,1]))
    else:
        L=positive(rod)
        if L<=r: raise ValueError('Rod must exceed crank radius')
        add('rod',[r+L/2,0,0],'link',L,lw,0,lt,hole); add('slider',[r+L,0,0],'slider',0,sw,sh,st,0)
        rev('crank','rod',[r/2,0],[-L/2,0]); rev('rod','slider',[L/2,0],[0,0])
    joints.append(dict(kind='prismatic',a='ground',b='slider',anchor_a_m=[0,0],anchor_b_m=[0,0],axis_a=[1,0],relative_angle_rad=0.))
    graph=dict(schema_version=1,bodies=bodies,joints=joints,driver_body=shafts[0],length_scale_m=max(.1,r),gravity_m_s2=[0,-9.81],loads=[])
    return graph,properties,shapes


def search(spec):
    import cadquery as cq
    if type(spec['schema_version']) is not int or spec['schema_version']!=1: raise ValueError('Unsupported compiler schema')
    n=spec['samples']; cases=spec['cases']; stages=spec['max_stages']; ratios=spec['stage_ratios']; radii=spec['radius_options_m']; rods=spec['rod_options_m']; kinds=spec['converters']
    if type(n) is not int or not 72<=n<=360 or not 1<=len(cases)<=4 or type(stages) is not int or not 0<=stages<=2: raise ValueError('Invalid budget')
    max_finalists = spec.get('max_finalists', 1)
    if type(max_finalists) is not int or not 1 <= max_finalists <= 8:
        raise ValueError('max_finalists must be in 1..8')
    if not radii or not kinds or len(set(kinds))!=len(kinds) or set(kinds)-{'yoke','slider_crank'} or ('slider_crank' in kinds and not rods): raise ValueError('Invalid library')
    if any(type(k) is not int or not 2<=abs(k)<=4 for k in ratios) or len(set(ratios))!=len(ratios): raise ValueError('Invalid stage options')
    for x in radii+rods: positive(x)
    if any(len(x)!=len(set(x)) for x in (radii,rods)) or len({c['id'] for c in cases})!=len(cases): raise ValueError('Duplicate options or cases')
    for c in cases:
        positive(c['rpm'])
        if any(l['body']!='slider' for l in c['loads']): raise ValueError('Only slider loads supported')
        for k,b in c['limits'].items():
            if k not in METRICS or not b or set(b)-{'min','max'} or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in b.values()) or b.get('min',0)>b.get('max',math.inf): raise ValueError('Invalid metric limit')
    converters=([None] if 'yoke' in kinds else [])+(rods if 'slider_crank' in kinds else [])
    if sum(len(ratios)**k for k in range(stages+1))*len(converters)*len(radii)>48: raise ValueError('Candidate budget exceeded')
    chains=[chain for k in range(stages+1) for chain in itertools.product(ratios,repeat=k)]
    rows=[]; output={'body':'slider','axis_world':[1,0]}
    for r,L,chain in itertools.product(radii,converters,chains):
        row=dict(radius_m=r,rod_m=L,stage_ratios=list(chain),converter='yoke' if L is None else 'slider_crank')
        try:
            graph,props,_=compile_chain(r,L,chain,spec['geometry'])
            cycles=abs(math.prod(chain)); resolution=n*cycles
            if 2*resolution>3600: raise ValueError('Output cycle resolution exceeds solver budget')
            result=evaluate(graph,output,cases,resolution)
            rows.append({**row,**result,'properties':props,'output_cycles':cycles})
        except (ValueError,np.linalg.LinAlgError) as exc: rows.append({**row,'failures':['compile_or_solve'],'error':str(exc)})
    accepted=sorted((r for r in rows if not r['failures']),key=lambda r:(r['moving_mass_kg'],r['worst_peak_torque_nm'],len(r['stage_ratios'])))
    finalists = []
    for row in accepted:
        graph,_,_=compile_chain(row['radius_m'],row['rod_m'],row['stage_ratios'],spec['geometry'])
        try: refined=evaluate(graph,output,cases,2*n*row['output_cycles'])
        except (ValueError,np.linalg.LinAlgError) as exc: refined={'failures':['graph_solve'],'error':str(exc)}
        row['refinement']=refined
        if not refined['failures']:
            finalists.append({**row, **refined, 'mechanism': graph, 'output': output})
            if len(finalists) == max_finalists:
                break
    result = {'schema_version':1,'backend':{'numpy':np.__version__,'cadquery':cq.__version__},'spec':spec,'candidates':rows,'coarse_accepted':len(accepted),'winner':finalists[0] if finalists else None,
            'limitations':['Bounded grammar: up to two ideal integer-ratio stages followed by a yoke or centered slider-crank. No arbitrary topology discovery.','CAD mass proxies for links, slider and stage rotors only; gear teeth, driven gears, pins, bearings, shafts, housing and guides omitted. Shaft spacing illustrative.','Ideal constraints, constant COM loads and speed, sampled limits and finite search. No contact, strength, tolerance, external validation or fabrication certification.']}
    if 'max_finalists' in spec:
        result['finalists'] = finalists
    return result


def export_winner(result,folder):
    w = result['winner']
    graph, props, shapes = compile_chain(w['radius_m'], w['rod_m'], w['stage_ratios'], result['spec']['geometry'])
    return export_solids(graph, props, shapes, folder)


def export_solids(graph, props, shapes, folder, *, part_files=None):
    """Place body-local solids at the model poses and check the STEP readback."""
    import cadquery as cq
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if part_files is None:
        part_files = {b['id']: b['id'] + '.step' for b in graph['bodies']}
    solids = []
    z = 0.
    measurements = {}
    for b in graph['bodies']:
        name = b['id']
        x, y, angle = b['pose']
        solid = shapes[name]
        height = solid.BoundingBox().zlen
        placed = solid.rotate((0, 0, 0), (0, 0, 1), math.degrees(angle)).translate((1000*x, 1000*y, z+height/2))
        path = folder / part_files[name]
        cq.exporters.export(placed, str(path))
        loaded = cq.importers.importStep(str(path)).val()
        if not loaded.isValid() or len(loaded.Solids()) != 1:
            raise RuntimeError('Invalid STEP solid: ' + name)
        measurements[name] = _check_solid(loaded, placed, props[name], name)
        solids.append(placed)
        z += height + 1
    compound = cq.Compound.makeCompound(solids)
    path = folder / 'assembly.step'
    cq.exporters.export(compound, str(path))
    loaded = cq.importers.importStep(str(path)).val()
    ordered = sorted(loaded.Solids(), key=lambda s: s.Center().z)
    if not loaded.isValid() or len(ordered) != len(solids):
        raise RuntimeError('Assembly STEP mismatch')
    for b, shape, reference in zip(graph['bodies'], ordered, solids):
        _check_solid(shape, reference, props[b['id']], b['id'])
    return {'solids': len(solids), 'parts': list(measurements), 'part_files': part_files, 'cadquery': cq.__version__,
            'step_properties': measurements, 'path': 'cad/assembly.step', 'volume_mm3': loaded.Volume(),
            'layout': 'separated illustrative Z layers, not physical assembly'}


def _check_solid(loaded, reference, props, name):
    volume = loaded.Volume()
    mass_per_mm3 = props['mass_kg'] / props['volume_mm3']
    mass = volume * mass_per_mm3
    tensor = np.asarray(loaded.matrixOfInertia(loaded))
    expected = np.asarray(reference.matrixOfInertia(reference))
    inertia = tensor[2, 2] * mass_per_mm3 * 1e-6
    center = loaded.Center().toTuple()
    a, b = loaded.BoundingBox(), reference.BoundingBox()
    if (math.dist(center, reference.Center().toTuple()) > 1e-5
            or any(abs(getattr(a, axis) - getattr(b, axis)) > 1e-5
                   for axis in ('xmin', 'xmax', 'ymin', 'ymax', 'zmin', 'zmax'))
            or not np.allclose(tensor, expected, rtol=1e-6, atol=1e-8 * expected[2, 2])
            or not math.isclose(mass, props['mass_kg'], rel_tol=1e-6)
            or not math.isclose(inertia, props['inertia_kg_m2'], rel_tol=1e-6)):
        raise RuntimeError('STEP pose or mass properties disagree: ' + name)
    return {'center_mm': center, 'volume_mm3': volume, 'mass_kg': mass, 'inertia_kg_m2': inertia}
