"""Preliminary external spur gear geometry and ideal stage load screening (SI)."""
import math
from itertools import product


def positive(v):
    if type(v) not in (int, float) or not math.isfinite(v) or v <= 0:
        raise ValueError('Expected positive finite number')
    return v


def gear_pair(ratio, teeth, module, angle=20.):
    """External, unshifted, full-depth rack geometry; ratio is output/input speed."""
    if type(ratio) is not int or ratio >= -1 or type(teeth) is not int or teeth < 1:
        raise ValueError('Require negative integer speed-up and positive driven teeth')
    positive(module)
    if not 15 <= angle <= 30: raise ValueError('Unsupported pressure angle')
    alpha=math.radians(angle); z=[-ratio*teeth,teeth]
    r=[module*t/2 for t in z]; ra=[x+module for x in r]; rb=[x*math.cos(alpha) for x in r]
    rf=[x-1.25*module for x in r]; a=sum(r)
    contact=(sum(math.sqrt(x*x-y*y) for x,y in zip(ra,rb))-a*math.sin(alpha))/(math.pi*module*math.cos(alpha))
    return dict(teeth=z,module_m=module,pitch_radius_m=r,tip_radius_m=ra,root_radius_m=rf,center_distance_m=a,
                contact_ratio=contact,root_clearance_m=.25*module,minimum_teeth=math.ceil(2/math.sin(alpha)**2),pressure_angle_deg=angle)


def stage_loads(graph, cases, samples):
    """Resolve actual ideal constraint multipliers, one report per angular stage."""
    from .planar import Mechanism
    stages=[]; offset=0
    for j in graph['joints']:
        if j['kind']=='angle_ratio':
            stages.append(dict(a=j['a'],b=j['b'],ratio=j['ratio'],index=offset,cases=[]))
        offset+=2 if j['kind'] in ('revolute','prismatic') else 1
    for case in cases:
        m=Mechanism({**graph,'loads':case['loads']}); result=m.simulate(case['rpm'],samples)
        for stage in stages:
            i=m.index[stage['b']]+2; k=stage['index']
            stage['cases'].append(dict(id=case['id'],peak_driven_torque_nm=max(abs(r['constraint_multipliers'][k]) for r in result['rows']),
                                       peak_driven_rpm=max(abs(r['v'][i])*60/(2*math.pi) for r in result['rows'])))
    return stages


def screen(stage, spec):
    """Check geometry and explicit allowable mesh force, not a gear rating calculation."""
    for k in ('max_center_distance_m','min_contact_ratio','bore_m','min_rim_m','allowable_mesh_force_n','service_factor'): positive(spec[k])
    if spec['service_factor']<1: raise ValueError('Service factor must be at least one')
    modules=spec['modules_m']; teeth=spec['driven_teeth']
    if not modules or not teeth or len(modules)*len(teeth)>100: raise ValueError('Invalid gear search budget')
    rows=[]
    for module,z in product(modules,teeth):
        p=gear_pair(stage['ratio'],z,module); failures=[]
        force=max(c['peak_driven_torque_nm'] for c in stage['cases'])/p['pitch_radius_m'][1]*spec['service_factor']
        if min(p['teeth'])<p['minimum_teeth']: failures.append('undercut_screen')
        if p['center_distance_m']>spec['max_center_distance_m']: failures.append('center_distance')
        if p['contact_ratio']<spec['min_contact_ratio']: failures.append('contact_ratio')
        if min(p['root_radius_m'])-spec['bore_m']/2<spec['min_rim_m']: failures.append('rim')
        if force>spec['allowable_mesh_force_n']: failures.append('mesh_force')
        rows.append({**p,'factored_tangential_force_n':force,'factored_radial_force_n':force*math.tan(math.radians(p['pressure_angle_deg'])),'failures':failures})
    valid=sorted((p for p in rows if not p['failures']),key=lambda p:(p['center_distance_m'],p['teeth'][1],p['module_m']))
    return {'stage':stage,'candidates':rows,'winner':valid[0] if valid else None}
