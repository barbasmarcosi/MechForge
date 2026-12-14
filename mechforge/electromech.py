"""Sourced brushed-DC gearmotor screening from manufacturer nameplate data. SI units.

A nameplate gives the no-load point (speed, current), the extrapolated stall point (torque,
current) and the rated voltage. The standard permanent-magnet DC model turns that into a
linear torque-speed envelope and a torque-proportional current line, both anchored on the
source's own numbers. Nothing here is invented: what the source does not give (winding
inductance, thermal curve, gearbox efficiency) stays out or is reported as implied.

The screened demand comes from a verified run (E028/E043): a load torque that the motor shaft
must hold at a required speed, with a declared duty class. Gates are the source's own limits,
plus a declared fraction of stall current, which the manufacturer recommends as a thermal
guideline.
"""
import argparse
import json
import math
from pathlib import Path
import time

from .run import canonical, digest

SPEED = 2 * math.pi / 60  # rpm -> rad/s


def gearmotor(record):
    """Validate a sourced nameplate and derive the output-shaft model."""
    for key in ('nominal_voltage_v', 'no_load_speed_rpm', 'no_load_current_a', 'stall_torque_nm',
                'stall_current_a', 'continuous_torque_nm', 'instantaneous_torque_nm', 'stall_current_fraction'):
        if type(record.get(key)) not in (int, float) or not math.isfinite(record[key]) or record[key] <= 0:
            raise ValueError('Invalid nameplate field ' + key)
    if not all(isinstance(record.get(k), str) and record[k] for k in ('manufacturer', 'item', 'source')):
        raise ValueError('Nameplate needs a citation: manufacturer, item and source')
    if record['no_load_current_a'] >= record['stall_current_a'] or record['no_load_speed_rpm'] <= 0:
        raise ValueError('No-load point must sit between zero and stall')
    if record['continuous_torque_nm'] > record['stall_torque_nm']:
        raise ValueError('Continuous torque exceeds stall torque')
    if not 0 < record['stall_current_fraction'] <= 1:
        raise ValueError('Stall current fraction must be in (0, 1]')
    motor = dict(record)
    motor['resistance_ohm'] = record['nominal_voltage_v'] / record['stall_current_a']
    # Friction is taken as constant (the no-load current), so output torque is proportional
    # to the current above no-load: the line must pass through both nameplate points.
    motor['torque_per_ampere_nm'] = record['stall_torque_nm'] / (record['stall_current_a'] - record['no_load_current_a'])
    return motor


def envelope(motor, voltage_v=None):
    """Available output torque at a speed, and the stall/no-load corners, at a supply voltage.

    For a brushed DC motor the stall current is V/R and the no-load speed scales with V,
    while the friction torque stays at its nameplate value.
    """
    v = motor['nominal_voltage_v'] if voltage_v is None else float(voltage_v)
    if not math.isfinite(v) or v <= 0:
        raise ValueError('Supply voltage must be positive')
    stall_current = v / motor['resistance_ohm']
    stall_torque = max(0., motor['torque_per_ampere_nm'] * (stall_current - motor['no_load_current_a']))
    no_load_speed = motor['no_load_speed_rpm'] * v / motor['nominal_voltage_v']

    def available(speed_rpm):
        if not math.isfinite(speed_rpm) or speed_rpm < 0:
            raise ValueError('Speed must be non-negative')
        return max(0., stall_torque * (1. - speed_rpm / no_load_speed)) if stall_torque else 0.

    return {'voltage_v': v, 'stall_torque_nm': stall_torque, 'stall_current_a': stall_current,
            'no_load_speed_rpm': no_load_speed, 'available': available}


def operating_point(motor, load_torque_nm, voltage_v=None):
    """Steady state under a constant load: speed from the envelope, current from torque."""
    line = envelope(motor, voltage_v)
    if not math.isfinite(load_torque_nm) or load_torque_nm < 0:
        raise ValueError('Load torque must be non-negative')
    if load_torque_nm > line['stall_torque_nm']:
        return {'status': 'stalled', 'load_torque_nm': load_torque_nm, **line}
    speed_rpm = line['no_load_speed_rpm'] * (1. - load_torque_nm / line['stall_torque_nm'])
    current_a = motor['no_load_current_a'] + load_torque_nm / motor['torque_per_ampere_nm']
    omega = speed_rpm * SPEED
    electrical_w = line['voltage_v'] * current_a
    mechanical_w = load_torque_nm * omega
    return {'status': 'turning', 'speed_rpm': speed_rpm, 'current_a': current_a,
            'mechanical_power_w': mechanical_w, 'electrical_power_w': electrical_w,
            'efficiency': mechanical_w / electrical_w, **line}


def screen(motor, cases):
    """Check each declared demand against the source's limits and the current guideline."""
    reports = []
    for case in cases:
        duty = case.get('duty', 'continuous')
        if duty not in ('continuous', 'instantaneous'):
            raise ValueError('Duty must be continuous or instantaneous')
        point = operating_point(motor, case['load_torque_nm'])
        failures = []
        if point['status'] == 'stalled':
            failures.append('load_exceeds_stall_torque')
            reports.append(dict(id=case['id'], duty=duty, load_torque_nm=case['load_torque_nm'],
                                failures=failures))
            continue
        cap = point['available'](case['speed_rpm'])
        if case['load_torque_nm'] > cap:
            failures.append('torque_exceeds_envelope_at_required_speed')
        current_fraction = point['current_a'] / motor['stall_current_a']
        if current_fraction > motor['stall_current_fraction']:
            failures.append('current_above_stall_fraction')
        limit = motor['continuous_torque_nm'] if duty == 'continuous' else motor['instantaneous_torque_nm']
        if case['load_torque_nm'] > limit:
            failures.append('above_' + duty + '_limit')
        reports.append(dict(id=case['id'], duty=duty, speed_rpm=case['speed_rpm'],
                            load_torque_nm=case['load_torque_nm'], steady_speed_rpm=point['speed_rpm'],
                            current_a=point['current_a'], current_fraction_of_stall=current_fraction,
                            available_torque_nm=cap, margin_nm=cap - case['load_torque_nm'],
                            efficiency=point['efficiency'], failures=failures))
    return reports


def build(request, out):
    start = time.perf_counter()
    motor = gearmotor(request['motor'])
    line = envelope(motor)
    # Independent identity checks on the sourced numbers themselves.
    # The line maximum T*omega/4 is the standard DC-machine peak; the source also states a
    # maximum power for this ratio (the gearbox-load footnote applies to higher ratios only).
    stated = request['motor'].get('stated_max_power_w')
    identity = None
    if stated is not None:
        derived = motor['stall_torque_nm'] * line['no_load_speed_rpm'] * SPEED / 4
        identity = {'line_maximum_power_w': derived, 'stated_max_power_w': stated,
                    'relative_difference': abs(derived - stated) / stated,
                    'tolerance': request['stated_max_power_tolerance'],
                    'within_tolerance': abs(derived - stated) / stated <= request['stated_max_power_tolerance']}
        if not identity['within_tolerance']:
            raise ValueError('Derived line maximum disagrees with the stated maximum power')
    # Voltage scaling must land back on the nameplate at the rated voltage.
    rated = envelope(motor, motor['nominal_voltage_v'])
    for key in ('stall_torque_nm', 'no_load_speed_rpm'):
        if not math.isclose(rated[key], request['motor'][key], rel_tol=1e-12):
            raise ValueError('Rated-voltage envelope does not reproduce the nameplate ' + key)
    if not math.isclose(rated['stall_current_a'], motor['stall_current_a'], rel_tol=1e-12):
        raise ValueError('Rated-voltage stall current does not reproduce the nameplate')
    # Implied drivetrain efficiency: motor-shaft electrical constants (SI torque equals
    # back-emf) referred through the gearbox against the nameplate stall torque. Diagnostic.
    implied = None
    if 'gear_ratio' in motor:
        omega_motor = line['no_load_speed_rpm'] * SPEED * motor['gear_ratio']
        kt_motor = (line['voltage_v'] - motor['no_load_current_a'] * motor['resistance_ohm']) / omega_motor
        net_motor_torque = kt_motor * (motor['stall_current_a'] - motor['no_load_current_a'])
        implied = motor['stall_torque_nm'] / (net_motor_torque * motor['gear_ratio'])
    report = dict(schema_version=1, motor=motor, voltage_scale_check='nameplate reproduced at rated voltage',
                  identity_check=identity, implied_drivetrain_efficiency=implied,
                  cases=screen(motor, request['cases']), source_sha256=digest(Path(__file__).read_bytes()),
                  wall_s=time.perf_counter() - start,
                  limitations=['Constant friction torque and a linear torque-speed line; no winding inductance, brush drop, temperature rise or duty-cycle thermal model.',
                               'Stall torque and current are the source extrapolations, which the manufacturer warns are not sustainable operating points.',
                               'The current guideline is the manufacturer recommendation, not a measured thermal limit.',
                               'Implied drivetrain efficiency assumes SI torque and back-emf constants are equal and an ideal gearbox; it is diagnostic only.'])
    if out is not None:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=False)
        (out / 'screen.json').write_bytes(canonical(report))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    result = build(json.loads(args.request.read_bytes()), args.out)
    for case in result['cases']:
        print(case['id'], case['failures'])
