"""Compare ideal linear reciprocation architectures under shared functional constraints."""
import argparse
import json
import math
from pathlib import Path


def motion(kind, radius, rod, theta):
    """Displacement in mm, derivatives with respect to input angle in radians."""
    s,c=math.sin(theta),math.cos(theta)
    if kind=='scotch_yoke': return radius*c,-radius*s,-radius*c
    if kind!='slider_crank' or rod is None or rod<=radius: raise ValueError('Unsupported or singular architecture')
    q=math.sqrt(rod**2-radius**2*s*s)
    return (radius*c+q-rod,-radius*s-radius**2*s*c/q,
            -radius*c-radius**2*(c*c-s*s)/q-radius**4*s*s*c*c/q**3)


def search(spec):
    stroke,rpm,force=map(spec.__getitem__,('stroke_mm','rpm','output_force_n'))
    if not all(math.isfinite(v) and v>0 for v in (stroke,rpm,force)): raise ValueError('Positive finite stroke, speed and force required')
    radius=stroke/2; omega=2*math.pi*rpm/60; n=spec['samples']; limits=spec['limits']
    if type(n) is not int or not 360<=n<=7200: raise ValueError('samples must be 360..7200')
    rods=spec['rod_options_mm']
    if len(rods)>100 or any(not math.isfinite(r) or r<=0 for r in rods): raise ValueError('Invalid rod grid')
    if any(not math.isfinite(limits[k]) or limits[k]<=0 for k in ('peak_speed_m_s','peak_acceleration_m_s2','peak_torque_nm','min_endpoint_ratio','max_endpoint_ratio')) or limits['min_endpoint_ratio']>limits['max_endpoint_ratio']: raise ValueError('Invalid limits')
    candidates=[]
    for kind,rod in [('scotch_yoke',None)]+[('slider_crank',r) for r in rods]:
        row={'architecture':kind,'crank_radius_mm':radius,'rod_mm':rod}
        if rod is not None and rod<=radius:
            candidates.append({**row,'failures':['singular_geometry']}); continue
        values=[motion(kind,radius,rod,2*math.pi*i/n) for i in range(n)]
        speed=max(abs(v)*omega/1000 for _,v,_ in values)
        accel=max(abs(a)*omega**2/1000 for _,_,a in values)
        # Constant signed output force; quasi-static virtual work, no moving inertia.
        torque=max(abs(force*v/1000) for _,v,_ in values)
        ratio=1. if rod is None else (1+radius/rod)/(1-radius/rod)
        metrics={'stroke_mm':2*radius,'peak_speed_m_s':speed,'peak_acceleration_m_s2':accel,'peak_torque_nm':torque,'endpoint_acceleration_ratio':ratio}
        failures=[k for k in ('peak_speed_m_s','peak_acceleration_m_s2','peak_torque_nm') if metrics[k]>limits[k]]
        if not limits['min_endpoint_ratio']<=ratio<=limits['max_endpoint_ratio']: failures.append('endpoint_acceleration_ratio')
        candidates.append({**row,**metrics,'failures':failures})
    accepted=sorted((r for r in candidates if not r['failures']),key=lambda r:(r['peak_acceleration_m_s2'],r['peak_torque_nm'],r['architecture'],r['rod_mm'] or 0))
    return {'schema_version':1,'spec':spec,'candidates':candidates,'accepted_count':len(accepted),'winner':accepted[0] if accepted else None,'limitations':['Ideal centered slider-crank and ideal Scotch yoke only. Exact stroke and endpoint ratio; speed, acceleration and torque peaks sampled.','Constant signed output force, virtual work only; no inertia, friction, contact stress, CAD, package constraints, external benchmarks or manufacturing validation. No global optimality claim.']}


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('spec',type=Path); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    a.output.write_text(json.dumps(search(json.loads(a.spec.read_text())),indent=2,allow_nan=False)+'\n')
