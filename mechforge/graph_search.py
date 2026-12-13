"""Bounded synthesis across graph templates and multiple operating cases."""
import argparse
import itertools
import json
import math
from pathlib import Path
import numpy as np
from .planar import Mechanism, vector


METRICS={'stroke_m','peak_speed_m_s','peak_acceleration_m_s2','peak_torque_nm','moving_mass_kg'}


def instantiate(obj,params):
    if isinstance(obj,dict):
        if '$param' in obj:
            if set(obj)-{'$param','scale','offset'}: raise ValueError('Invalid parameter expression')
            return params[obj['$param']]*obj.get('scale',1)+obj.get('offset',0)
        return {k:instantiate(v,params) for k,v in obj.items()}
    if isinstance(obj,list): return [instantiate(v,params) for v in obj]
    return obj


def evaluate(graph,output,cases,n):
    axis=vector(output['axis_world'],2)
    if abs(np.linalg.norm(axis)-1)>1e-9: raise ValueError('Output axis must be unit length')
    reports=[]; failures=[]
    for case in cases:
        m=Mechanism({**graph,'loads':case['loads']}); i=m.index[output['body']]
        result=m.simulate(case['rpm'],n); rows=result['rows']
        x=[np.dot(r['q'][i:i+2],axis) for r in rows]; v=[abs(np.dot(r['v'][i:i+2],axis)) for r in rows]; a=[abs(np.dot(r['a'][i:i+2],axis)) for r in rows]
        metrics={'stroke_m':float(max(x)-min(x)),'peak_speed_m_s':float(max(v)),'peak_acceleration_m_s2':float(max(a)),
                 'peak_torque_nm':result['summary']['peak_abs_driver_torque_nm'],'moving_mass_kg':float(sum(m.mass[::3]))}
        rejected=[]
        for key,bounds in case['limits'].items():
            if any((bound=='min' and metrics[key]<v) or (bound=='max' and metrics[key]>v) for bound,v in bounds.items()): rejected.append(key)
        failures.extend(case['id']+':'+k for k in rejected)
        reports.append({'id':case['id'],'metrics':metrics,'summary':result['summary'],'failures':rejected})
    return {'cases':reports,'failures':failures,'worst_peak_torque_nm':max(r['metrics']['peak_torque_nm'] for r in reports),'moving_mass_kg':reports[0]['metrics']['moving_mass_kg']}


def search(spec):
    if spec['schema_version']!=1: raise ValueError('Unsupported graph search schema')
    n=spec['samples']; cases=spec['cases']; templates=spec['templates']
    if type(n) is not int or not 72<=n<=360 or not 1<=len(cases)<=4 or not 1<=len(templates)<=8: raise ValueError('Search budget exceeded or empty')
    for group in (cases,templates):
        if len({x['id'] for x in group})!=len(group): raise ValueError('Duplicate IDs')
    for case in cases:
        if not math.isfinite(case['rpm']) or case['rpm']<=0: raise ValueError('Invalid speed')
        for k,b in case['limits'].items():
            if k not in METRICS or not b or set(b)-{'min','max'} or any(not math.isfinite(v) or v<0 for v in b.values()) or b.get('min',0)>b.get('max',math.inf): raise ValueError('Invalid limit')
    grids=[]
    for template in templates:
        params=template['parameters']; names=sorted(params)
        if any(not params[k] or any(not math.isfinite(v) for v in params[k]) for k in names): raise ValueError('Invalid parameter domain')
        count=math.prod(len(params[k]) for k in names)
        if count>32 or sum(x[2] for x in grids)+count>32: raise ValueError('Grid budget exceeded')
        grids.append((template,names,count))
    candidates=[]
    for template,names,_ in grids:
        for values in itertools.product(*(template['parameters'][k] for k in names)):
            params=dict(zip(names,values)); graph=instantiate(template['mechanism'],params); row={'template':template['id'],'parameters':params}
            try: result=evaluate(graph,template['output'],cases,n)
            except (ValueError,np.linalg.LinAlgError) as exc:
                candidates.append({**row,'failures':['graph_solve'],'error':str(exc)}); continue
            candidates.append({**row,**result})
    passed=sorted((r for r in candidates if not r['failures']),key=lambda r:(r['moving_mass_kg'],r['worst_peak_torque_nm'],r['template']))
    winner=None
    for row in passed:
        t=next(t for t in templates if t['id']==row['template']); graph=instantiate(t['mechanism'],row['parameters'])
        try: refined=evaluate(graph,t['output'],cases,2*n)
        except (ValueError,np.linalg.LinAlgError) as exc: refined={'failures':['graph_solve'],'error':str(exc)}
        row['refinement']=refined
        if not refined['failures']:
            winner={'template':row['template'],'parameters':row['parameters'],'mechanism':graph,'output':t['output'],**refined}; break
    return {'schema_version':1,'backend':{'numpy':np.__version__},'candidates':candidates,'coarse_accepted':len(passed),'winner':winner,
            'limitations':['Finite supplied topology and affine parameter templates; initial assembly must be consistent. COM output projected along world axis. No automatic discovery of arbitrary topologies.','Multi-case hard filters use sampled peaks, no certified global bounds; mass-first coarse ranking, selected passes refined. Constant loads and prescribed speed only. No contact, gear geometry, manufacturing or external validation.']}


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('spec',type=Path); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    a.output.write_text(json.dumps(search(json.loads(a.spec.read_text())),indent=2,allow_nan=False)+'\n')
