"""Coupled preliminary spur-pair and two isolated uniform shaft screens."""
import numpy as np
from .drivetrain import screen, positive
from .shaft import search as shaft_search


def search(spec):
    if type(spec['schema_version']) is not int or spec['schema_version']!=1: raise ValueError('Unsupported stage schema')
    stage=spec['stage']; gear=spec['gear']; shaft=spec['shaft']; diameters=spec['diameters_m']
    if not diameters or len(diameters)>12 or len(set(diameters))!=len(diameters): raise ValueError('Invalid bore grid')
    if len(diameters)*len(gear['modules_m'])*len(gear['driven_teeth'])>200: raise ValueError('Stage search budget exceeded')
    rpm=max(positive(c['peak_driven_rpm']) for c in stage['cases']); ratio=abs(stage['ratio']); rows=[]
    for d in sorted(diameters):
        positive(d)
        for p in screen(stage,{**gear,'bore_m':d})['candidates']:
            row={'bore_m':d,'gear':p,'failures':list(p['failures'])}
            if row['failures']: rows.append(row); continue
            ft=p['factored_tangential_force_n']; fr=p['factored_radial_force_n']; reports=[]
            for i,name in enumerate(('driver','driven')):
                support=shaft[name]; span=positive(support['span_m']); center=span/2; torque=ft*p['pitch_radius_m'][i]
                request={**support,'schema_version':1,'diameters_m':[d],'rpm':rpm/ratio if i==0 else rpm,
                         'radial_loads':[{'x_m':center,'force_n':[ft,fr]}],
                         'torques':[{'x_m':0.,'torque_nm':torque},{'x_m':center,'torque_nm':-torque}]}
                result=shaft_search(request)['candidates'][0]; reports.append({'side':name,**result})
                row['failures'].extend(name+':'+f for f in result['failures'])
            rows.append({**row,'shafts':reports})
    valid=sorted((r for r in rows if not r['failures']),key=lambda r:(r['gear']['center_distance_m'],r['bore_m'],r['gear']['teeth'][1]))
    return {'schema_version':1,'backend':{'numpy':np.__version__},'spec':spec,'candidates':rows,'winner':valid[0] if valid else None,
            'limitations':['One external spur pair, common nominal bore/shaft diameter, separate uniform centered-load simply supported shafts, factored mesh force and torque only. No fit/tolerances, actual teeth, hub/key, actual bearing selection, additional mechanism loads, fatigue, critical speed or coupled inertia/layout feedback.','Finite geometry grid and ideal sampled load envelope. This is a local component compatibility screen, not validation of the full drivetrain or certification.']}
