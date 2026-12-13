"""Explicit illustrative motor envelopes and prescribed-speed / startup gates."""
import math
from .forward import simulate
from .planar import Mechanism
from .drivetrain import positive


def motor_model(motor):
    for k in ('stall_torque_nm','no_load_rpm','continuous_torque_nm','brake_torque_nm','gain_nms','rotor_inertia_kg_m2'): positive(motor[k])
    if motor['continuous_torque_nm']>motor['stall_torque_nm']: raise ValueError('Continuous torque exceeds stall torque')
    return motor


def capacity(motor, omega):
    """Positive-speed motoring and independent bounded regenerative braking assumption."""
    return motor['stall_torque_nm']*max(0.,1.-abs(omega)/(motor['no_load_rpm']*2*math.pi/60))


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
        command=motor['gain_nms']*(target-rate)
        # Symmetric drive model: cap applies when torque assists rotation; otherwise braking.
        motoring=command*rate>=0
        limit=capacity(motor,rate) if motoring else motor['brake_torque_nm']
        return max(-limit,min(limit,command))
    bodies=[{**b,'inertia_kg_m2':b['inertia_kg_m2']+(motor['rotor_inertia_kg_m2'] if b['id']==graph['driver_body'] else 0.)} for b in graph['bodies']]
    request=dict(mechanism={**graph,'bodies':bodies,'loads':case['loads']},dt_s=dt,steps=steps,motor_torque_nm=0.,motor_damping_nms=0.,initial_omega_rad_s=0.)
    result=simulate(request,drive=drive)
    refined=simulate({**request,'dt_s':dt/2,'steps':2*steps},drive=drive)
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
