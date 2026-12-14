"""Explicit illustrative motor envelopes and prescribed-speed / startup gates."""
import math
import numpy as np
from .forward import simulate
from .planar import Mechanism
from .drivetrain import positive
from .drive_limits import RAD_S_PER_RPM, motoring_torque


def motor_model(motor):
    for k in ('stall_torque_nm','no_load_rpm','continuous_torque_nm','brake_torque_nm','gain_nms'): positive(motor[k])
    # Rotor inertia may be zero when the drive loop is much faster than the mechanism
    # (timescale separation): the motor's own spin-up is then verified analytically instead
    # of being resolved inside the mechanism transient.
    if type(motor['rotor_inertia_kg_m2']) not in (int, float) or not math.isfinite(motor['rotor_inertia_kg_m2']) or motor['rotor_inertia_kg_m2'] < 0:
        raise ValueError('Invalid rotor inertia')
    if motor['continuous_torque_nm']>motor['stall_torque_nm']: raise ValueError('Continuous torque exceeds stall torque')
    return motor


def capacity(motor, omega):
    """Positive-speed motoring and independent bounded regenerative braking assumption."""
    return motoring_torque(omega, motor.get('intrinsic_stall_torque_nm', motor['stall_torque_nm']),
                           motor['no_load_rpm'] * RAD_S_PER_RPM, motor['stall_torque_nm'],
                           motor.get('max_output_power_w'))


def _command(motor, target, rate):
    command = motor['gain_nms'] * (target - rate)
    limit = capacity(motor, rate) if command * rate >= 0 else motor['brake_torque_nm']
    return max(-limit, min(limit, command))


def steady(graph, cases, samples, motor):
    motor_model(motor); reports=[]
    for c in cases:
        r=Mechanism({**graph,'loads':c['loads']}).simulate(c['rpm'],samples)
        torques=[x['driver_torque_nm'] for x in r['rows'][:-1]]
        omega=c['rpm']*2*math.pi/60; cap=capacity(motor,omega)
        peak=max(0.,max(torques)); brake=max(0.,-min(torques)); rms=math.sqrt(sum(t*t for t in torques)/len(torques)); failures=[]
        if peak>cap: failures.append('motoring_peak')
        if brake>motor['brake_torque_nm']: failures.append('braking_peak')
        if rms>motor['continuous_torque_nm']: failures.append('continuous_rms')
        reports.append(dict(id=c['id'],motoring_peak_nm=peak,braking_peak_nm=brake,rms_nm=rms,available_motoring_nm=cap,failures=failures))
    return reports


def startup(graph, case, motor, spec):
    motor_model(motor); target=case['rpm']*2*math.pi/60
    for k in ('dt_s','duration_s','min_revolutions','speed_tolerance_fraction','max_energy_error_j','max_refinement_rpm','max_refinement_revolutions'): positive(spec[k])
    if spec['speed_tolerance_fraction']>=1: raise ValueError('Invalid speed tolerance')
    dt=spec['dt_s']; steps=round(spec['duration_s']/dt)
    if not 1<=steps<=1000 or abs(steps*dt-spec['duration_s'])>1e-10: raise ValueError('Invalid startup step budget')
    def drive(rate):
        return _command(motor, target, rate)
    bodies=[{**b,'inertia_kg_m2':b['inertia_kg_m2']+(motor['rotor_inertia_kg_m2'] if b['id']==graph['driver_body'] else 0.)} for b in graph['bodies']]
    request=dict(mechanism={**graph,'bodies':bodies,'loads':case['loads']},dt_s=dt,steps=steps,motor_torque_nm=0.,motor_damping_nms=0.,initial_omega_rad_s=0.)
    if 'integrator' in spec:
        request['integrator'] = spec['integrator']
    result=simulate(request,drive=drive)
    refined=simulate({**request,'dt_s':dt/2,'steps':2*steps,'rtol':1e-8,'atol':1e-10},drive=drive)
    def metrics(r):
        rows=r['rows']; rev=(rows[-1]['theta_rad']-rows[0]['theta_rad'])/(2*math.pi)
        tail=rows[math.ceil(.8*(len(rows)-1)):]; error=max(abs(x['omega_rad_s']-target)/target for x in tail)
        failures=[]
        if rev<spec['min_revolutions']: failures.append('startup_rotation')
        if error>spec['speed_tolerance_fraction']: failures.append('startup_speed')
        if r['summary']['max_energy_balance_error_j']>spec['max_energy_error_j']: failures.append('energy_residual')
        return dict(revolutions=rev,tail_speed_error_fraction=error,final_rpm=rows[-1]['omega_rad_s']*60/(2*math.pi),summary=r['summary'],failures=failures)
    a,b=metrics(result),metrics(refined)
    delta={'rpm':abs(a['final_rpm']-b['final_rpm']),'revolutions':abs(a['revolutions']-b['revolutions'])}
    failures=set(a['failures']+b['failures'])
    if delta['rpm']>spec['max_refinement_rpm'] or delta['revolutions']>spec['max_refinement_revolutions']: failures.add('time_refinement')
    return {'case':case['id'],'coarse':a,'refined':b,'refinement_delta':delta,'failures':sorted(failures),'trajectory':refined['rows']}


PERIODIC_KEYS=('dt_s','segment_steps','segments','phases_deg','speed_tolerance_fraction','max_cycle_change_fraction',
               'max_phase_spread_fraction','max_energy_error_j','max_refinement_fraction')


def _long_run(request, dt, steps, segments, drive):
    """Chain forward segments (each <= 2000 steps) from the end state of the previous one."""
    rows=[]; energy=[]; t0=0.; req=dict(request)
    for k in range(segments):
        r=simulate({**req,'dt_s':dt,'steps':steps},drive=drive)
        part=r['rows'] if k==0 else r['rows'][1:]
        rows+=[{'time_s':t0+x['time_s'],'theta_rad':x['theta_rad'],'omega_rad_s':x['omega_rad_s'],'applied_torque_nm':x['applied_torque_nm']} for x in part]
        energy.append(r['summary']['max_energy_balance_error_j']); t0+=steps*dt
        end=r['rows'][-1]; req={**req,'initial_theta_rad':end['theta_rad'],'initial_q':end['q'],'initial_omega_rad_s':end['omega_rad_s']}
    return rows,energy


def _revolutions(rows, theta0, target, samples=72):
    """Speed over the last two complete driver revolutions, interpolated at the same crank angles."""
    th=np.array([r['theta_rad'] for r in rows]); om=np.array([r['omega_rad_s'] for r in rows]); t=np.array([r['time_s'] for r in rows])
    K=int(math.floor((th[-1]-theta0)/(2*math.pi)))
    if K<2: return {'complete_revolutions':K,'failures':['too_few_revolutions']}
    lo=theta0+2*math.pi*(K-2); i0=max(0,int(np.argmax(th>=lo))-1)
    if np.any(np.diff(th[i0:])<=0): return {'complete_revolutions':K,'failures':['non_monotonic']}
    phi=np.linspace(0.,2*math.pi,samples,endpoint=False)
    prev=np.interp(lo+phi,th,om); last=np.interp(lo+2*math.pi+phi,th,om)
    t_rev=[float(np.interp(theta0+2*math.pi*j,th,t)) for j in (K-2,K-1,K)]
    mean=[2*math.pi/(t_rev[1]-t_rev[0]),2*math.pi/(t_rev[2]-t_rev[1])]
    return {'complete_revolutions':K,'last_revolution_mean_rpm':mean[1]*60/(2*math.pi),'previous_revolution_mean_rpm':mean[0]*60/(2*math.pi),
            'last_revolution_speed_band_rpm':[float(last.min())*60/(2*math.pi),float(last.max())*60/(2*math.pi)],
            'last_revolution_max_speed_error_fraction':float(np.max(np.abs(last-target))/target),
            'cycle_change_fraction':float(np.max(np.abs(last-prev))/target),'last_revolution_mean_rad_s':mean[1],'failures':[]}


def periodic(graph, case, motor, spec):
    """E038: long startup from several initial crank phases, then periodic-speed checks.

    Each phase is run for segments*segment_steps steps of dt_s (segments chained from the end state),
    then the last two complete driver revolutions are compared: speed band against the target, change
    from one revolution to the next at the same angle, spread of the last-revolution mean speed across
    phases, energy residual per segment, and a dt/2 rerun of the first phase. Fixed-step RK4 on the
    native one-DOF model; no external solver.
    """
    motor_model(motor)
    if set(spec)!=set(PERIODIC_KEYS): raise ValueError('periodic spec: '+', '.join(PERIODIC_KEYS))
    for k in ('dt_s','speed_tolerance_fraction','max_cycle_change_fraction','max_phase_spread_fraction','max_energy_error_j','max_refinement_fraction'): positive(spec[k])
    steps,segs,phases=spec['segment_steps'],spec['segments'],spec['phases_deg']
    if type(steps) is not int or not 1<=steps<=1000 or type(segs) is not int or not 1<=segs<=10: raise ValueError('Invalid periodic step budget')
    if not (isinstance(phases,list) and 1<=len(phases)<=8 and all(type(p) in (int,float) and 0<=p<360 for p in phases) and len(set(phases))==len(phases)):
        raise ValueError('phases_deg: 1..8 distinct angles in [0, 360)')
    target=case['rpm']*2*math.pi/60
    def drive(rate):
        return _command(motor, target, rate)
    bodies=[{**b,'inertia_kg_m2':b['inertia_kg_m2']+(motor['rotor_inertia_kg_m2'] if b['id']==graph['driver_body'] else 0.)} for b in graph['bodies']]
    base=dict(mechanism={**graph,'bodies':bodies,'loads':case['loads']},motor_torque_nm=0.,motor_damping_nms=0.,initial_omega_rad_s=0.)
    mech=Mechanism(base['mechanism']); theta_init=float(mech.initial[mech.index[graph['driver_body']]+2])
    runs=[]; failures=set()
    for p in phases:
        th0=theta_init+math.radians(p)
        rows,energy=_long_run({**base,'initial_theta_rad':th0},spec['dt_s'],steps,segs,drive)
        rev=_revolutions(rows,th0,target)
        f=list(rev['failures'])
        if not f:
            if rev['last_revolution_max_speed_error_fraction']>spec['speed_tolerance_fraction']: f.append('periodic_speed')
            if rev['cycle_change_fraction']>spec['max_cycle_change_fraction']: f.append('not_periodic')
        if max(energy)>spec['max_energy_error_j']: f.append('energy_residual')
        runs.append({'phase_deg':p,'duration_s':segs*steps*spec['dt_s'],'segment_max_energy_error_j':energy,**rev,'failures':f,
                     'trajectory':rows[::max(1,len(rows)//400)]})
        failures.update('phase%g:%s'%(p,x) for x in f)
    means=[r['last_revolution_mean_rpm'] for r in runs if 'last_revolution_mean_rpm' in r]
    spread=(max(means)-min(means))/case['rpm'] if len(means)==len(runs) else None
    if spread is None: failures.add('phase_spread_unavailable')
    elif spread>spec['max_phase_spread_fraction']: failures.add('phase_spread')
    th0=theta_init+math.radians(phases[0])
    rows,energy=_long_run({**base,'initial_theta_rad':th0},spec['dt_s']/2,steps,2*segs,drive)
    fine=_revolutions(rows,th0,target)
    ref=None
    if 'last_revolution_mean_rpm' in fine and 'last_revolution_mean_rpm' in runs[0]:
        ref=abs(fine['last_revolution_mean_rpm']-runs[0]['last_revolution_mean_rpm'])/case['rpm']
        if ref>spec['max_refinement_fraction']: failures.add('time_refinement')
    else: failures.add('time_refinement_unavailable')
    return {'case':case['id'],'target_rpm':case['rpm'],'phases':runs,'phase_spread_fraction':spread,
            'refined_first_phase':{k:v for k,v in fine.items()},'refined_segment_max_energy_error_j':energy,'refinement_fraction':ref,
            'failures':sorted(failures)}
