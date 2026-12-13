"""Opt-in actuator and gear feasibility gate over compiler candidates."""
import numpy as np
from .compiler import search as compile_search, compile_chain
from .graph_search import evaluate
from .actuation import steady, startup, periodic, motor_model
from .drivetrain import stage_loads, screen


def search(spec):
    if type(spec['schema_version']) is not int or spec['schema_version']!=1: raise ValueError('Unsupported physical screen schema')
    base=spec['compiler']; motors=spec['motors']; motor_ids=[m['id'] for m in motors]
    if not 1<=len(motors)<=4 or len(set(motor_ids))!=len(motor_ids): raise ValueError('Invalid motor library')
    for m in motors: motor_model(m)
    case=next((c for c in base['cases'] if c['id']==spec['startup_case']),None)
    if case is None: raise ValueError('Unknown startup case')
    compiled=compile_search(base); rows=[]; winner=None
    candidates=sorted((r for r in compiled['candidates'] if not r['failures']),key=lambda r:(r['moving_mass_kg'],r['worst_peak_torque_nm']))
    if len(candidates)*len(motors)>12: raise ValueError('Physical gate budget exceeded; narrow grid')
    for row in candidates:
        graph,_,_=compile_chain(row['radius_m'],row['rod_m'],row['stage_ratios'],base['geometry'])
        n=2*base['samples']*row['output_cycles']; refined=evaluate(graph,{'body':'slider','axis_world':[1,0]},base['cases'],n)
        if refined['failures']:
            rows.append({'candidate':row,'failures':['refined_kinematics_or_dynamics']}); continue
        stages=stage_loads(graph,base['cases'],n) if row['stage_ratios'] else []
        # Positive ratios require a different transmission architecture, not external spur pairs.
        if any(s['ratio']>=0 for s in stages):
            rows.append({'candidate':row,'failures':['unsupported_transmission']}); continue
        gears=[screen(s,spec['gear']) for s in stages]
        if any(g['winner'] is None for g in gears):
            rows.append({'candidate':row,'gears':gears,'failures':['gear_screen']}); continue
        for motor in motors:
            record={'candidate':row,'motor_id':motor['id'],'gears':gears,'steady':steady(graph,base['cases'],n,motor)}
            failures=[c['id']+':'+f for c in record['steady'] for f in c['failures']]
            if not failures:
                try:
                    record['startup']=startup(graph,case,motor,spec['startup']); failures=record['startup']['failures']
                except (ValueError,np.linalg.LinAlgError) as exc:
                    failures=['startup_solver']; record['error']=str(exc)
            if not failures and 'periodic' in spec:
                # E038 opt-in: long startup from several phases and periodic speed checks
                try:
                    record['periodic']=periodic(graph,case,motor,spec['periodic']); failures=['periodic:'+f for f in record['periodic']['failures']]
                except (ValueError,np.linalg.LinAlgError) as exc:
                    failures=['periodic_solver']; record['error']=str(exc)
            record['failures']=failures; rows.append(record)
            if not failures and winner is None: winner={**record,'mechanism':graph,'refined':refined}
    return {'schema_version':1,'backend':compiled['backend'],'compiler_candidates':compiled['candidates'],'candidates':rows,'winner':winner,
            'limitations':['Preliminary ideal graph gate; gear geometry and explicit allowable mesh force only, no tooth strength, shafts, bearings, actual gear geometry, losses, inertia or layout feedback.','Illustrative motor envelope, equivalent rotor inertia and saturated proportional speed controller; no current, thermal or electrical model, real motor validation or catalog data. RMS torque is a screening assumption.','Startup is one specified phase and case, two sampled time steps; no guaranteed bounds, no certification. Ranking is proxy moving mass then coarse torque then motor input order. Motor mass excluded.']}
