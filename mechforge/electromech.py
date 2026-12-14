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
from .drive_limits import RAD_S_PER_RPM as SPEED, motoring_torque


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
    for key in ('rotor_inertia_kg_m2', 'thermal_resistance_k_per_w', 'max_winding_temperature_c',
                'ambient_temperature_c', 'thermal_resistance_winding_housing_k_per_w',
                'winding_time_constant_s'):
        if key in record and (type(record[key]) not in (int, float) or not math.isfinite(record[key]) or record[key] <= 0):
            raise ValueError('Invalid sourced field ' + key)
    if 'max_winding_temperature_c' in motor and 'thermal_resistance_k_per_w' not in motor:
        raise ValueError('A winding temperature limit needs the sourced thermal resistance')
    return motor


def winding_temperature(motor, current_a):
    """Steady winding temperature from the sourced thermal data, or None without it.

    theta = ambient + I^2 R (Rth_winding-housing + Rth_housing-ambient); the datasheet's two
    thermal resistances are given summed in the request as one winding-to-ambient figure.
    """
    if 'thermal_resistance_k_per_w' not in motor:
        return None
    rise = current_a ** 2 * motor['resistance_ohm'] * motor['thermal_resistance_k_per_w']
    return motor.get('ambient_temperature_c', 25.) + rise


def reflect(motor, gear):
    """Refer a motor nameplate through a sourced gearhead: torque x ratio x efficiency,
    speed / ratio, rotor inertia x ratio squared (ideal inertia transformation - efficiency
    changes torque, not inertia), and the motor-side no-load current stays.

    The reflected torque limits are capped at the gearhead's own mechanical limits when the
    request declares them: the motor's stall torque multiplied by the ratio can exceed what
    the gearhead may transmit, and the drive must never be credited with that.
    """
    if type(gear.get('ratio')) not in (int, float) or not math.isfinite(gear['ratio']) or gear['ratio'] <= 0:
        raise ValueError('Gear ratio must be positive finite')
    if type(gear.get('efficiency')) not in (int, float) or not math.isfinite(gear['efficiency']) or not 0 < gear['efficiency'] <= 1:
        raise ValueError('Gear efficiency must be in (0, 1]')
    if not all(k in gear for k in ('manufacturer', 'item', 'source')):
        raise ValueError('Gearhead needs a citation: manufacturer, item and source')
    for key in ('max_continuous_torque_nm', 'max_intermittent_torque_nm', 'max_continuous_power_w',
                'max_intermittent_power_w', 'max_continuous_input_speed_rpm', 'max_motor_speed_rpm'):
        if key in gear and (type(gear[key]) not in (int, float) or not math.isfinite(gear[key]) or gear[key] <= 0):
            raise ValueError('Invalid sourced gearhead field ' + key)
    out = dict(motor)
    k = gear['ratio'] * gear['efficiency']
    caps = {'stall_torque_nm': None, 'continuous_torque_nm': None, 'instantaneous_torque_nm': None}
    if 'max_intermittent_torque_nm' in gear:
        caps['stall_torque_nm'] = caps['instantaneous_torque_nm'] = gear['max_intermittent_torque_nm']
    if 'max_continuous_torque_nm' in gear:
        caps['continuous_torque_nm'] = gear['max_continuous_torque_nm']
    binding = {}
    for key, cap in caps.items():
        reflected = motor[key] * k
        if cap is not None and reflected > cap:
            binding[key] = cap
        out[key] = cap if cap is not None and reflected > cap else reflected
    out['no_load_speed_rpm'] = motor['no_load_speed_rpm'] / gear['ratio']
    out['torque_per_ampere_nm'] = motor['torque_per_ampere_nm'] * k
    if 'rotor_inertia_kg_m2' in motor:
        out['rotor_inertia_kg_m2'] = motor['rotor_inertia_kg_m2'] * gear['ratio'] ** 2
    out['gear'] = dict(gear)
    out['gear_limits_binding'] = binding
    # Input-speed gate: the motor's no-load speed is what the gearhead input sees unloaded.
    if 'max_continuous_input_speed_rpm' in gear and motor['no_load_speed_rpm'] > gear['max_continuous_input_speed_rpm']:
        raise ValueError('Gearhead input speed exceeded at no load: %.0f rpm > %.0f rpm'
                         % (motor['no_load_speed_rpm'], gear['max_continuous_input_speed_rpm']))
    if 'max_motor_speed_rpm' in gear and motor['no_load_speed_rpm'] > gear['max_motor_speed_rpm']:
        raise ValueError('Motor overspeeds at no load: %.0f rpm > %.0f rpm'
                         % (motor['no_load_speed_rpm'], gear['max_motor_speed_rpm']))
    return out


def envelope(motor, voltage_v=None):
    """Available output torque at a speed, and the stall/no-load corners, at a supply voltage.

    For a brushed DC motor the stall current is V/R and the no-load speed scales with V,
    while the friction torque stays at its nameplate value.
    """
    v = motor['nominal_voltage_v'] if voltage_v is None else float(voltage_v)
    if not math.isfinite(v) or v <= 0:
        raise ValueError('Supply voltage must be positive')
    stall_current = v / motor['resistance_ohm']
    line_stall = max(0., motor['torque_per_ampere_nm'] * (stall_current - motor['no_load_current_a']))
    # The working record's stall torque is already capped by any declared gearhead limit
    # (reflect()), so the envelope must not credit the drive with more than the record holds.
    stall_torque = min(line_stall, motor['stall_torque_nm'])
    no_load_speed = motor['no_load_speed_rpm'] * v / motor['nominal_voltage_v']

    def available(speed_rpm):
        if not math.isfinite(speed_rpm) or speed_rpm < 0:
            raise ValueError('Speed must be non-negative')
        return motoring_torque(speed_rpm * SPEED, line_stall, no_load_speed * SPEED,
                               stall_torque, motor.get('gear', {}).get('max_intermittent_power_w'))

    return {'voltage_v': v, 'stall_torque_nm': stall_torque, 'stall_current_a': stall_current,
            'intrinsic_stall_torque_nm': line_stall,
            'no_load_speed_rpm': no_load_speed, 'available': available}


def operating_point(motor, load_torque_nm, voltage_v=None):
    """Steady state under a constant load: speed from the envelope, current from torque."""
    line = envelope(motor, voltage_v)
    if not math.isfinite(load_torque_nm) or load_torque_nm < 0:
        raise ValueError('Load torque must be non-negative')
    if line['intrinsic_stall_torque_nm'] == 0 or load_torque_nm >= line['intrinsic_stall_torque_nm']:
        return {'status': 'stalled', 'load_torque_nm': load_torque_nm, **line}
    if load_torque_nm > line['stall_torque_nm']:
        return {'status': 'over_torque_limit', 'load_torque_nm': load_torque_nm, **line}
    speed_rpm = line['no_load_speed_rpm'] * (1. - load_torque_nm / line['intrinsic_stall_torque_nm'])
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
        if not math.isfinite(case['speed_rpm']) or case['speed_rpm'] < 0:
            raise ValueError('Speed must be non-negative')
        point = operating_point(motor, case['load_torque_nm'])
        failures = []
        if point['status'] == 'stalled':
            failures.append('load_exceeds_stall_torque')
            reports.append(dict(id=case['id'], duty=duty, load_torque_nm=case['load_torque_nm'],
                                failures=failures))
            continue
        if point['status'] == 'over_torque_limit':
            reports.append(dict(id=case['id'], duty=duty, load_torque_nm=case['load_torque_nm'],
                                failures=['above_instantaneous_limit']))
            continue
        cap = point['available'](case['speed_rpm'])
        if case['load_torque_nm'] > cap:
            failures.append('torque_exceeds_envelope_at_required_speed')
        if case['speed_rpm'] > point['no_load_speed_rpm']:
            failures.append('required_speed_above_no_load_speed')
        current_fraction = point['current_a'] / motor['stall_current_a']
        if current_fraction > motor['stall_current_fraction']:
            failures.append('current_above_stall_fraction')
        limit = motor['continuous_torque_nm'] if duty == 'continuous' else motor['instantaneous_torque_nm']
        if case['load_torque_nm'] > limit:
            failures.append('above_' + duty + '_limit')
        # Gearhead mechanical limits, when the request declares them: transmitted power and
        # input speed at the operating point. Torque limits are already capped in reflect().
        gear = motor.get('gear', {})
        load_power_w = case['load_torque_nm'] * case['speed_rpm'] * SPEED
        power_limit = gear.get('max_continuous_power_w' if duty == 'continuous' else 'max_intermittent_power_w')
        if power_limit is not None and load_power_w > power_limit:
            failures.append('power_above_gearhead_limit')
        input_speed = gear.get('max_continuous_input_speed_rpm')
        motor_input = case['speed_rpm'] * gear.get('ratio', 1.)
        speed_limit = min([s for s in (input_speed, gear.get('max_motor_speed_rpm')) if s is not None],
                          default=None)
        if speed_limit is not None and motor_input > speed_limit:
            failures.append('input_speed_above_limit')
        theta = winding_temperature(motor, point['current_a'])
        thermal = None
        unverified = ['controller_ratings', 'radial_axial_load_ratings', 'braking_capacity']
        if duty == 'instantaneous':
            unverified.append('overload_duration')
        if power_limit is None:
            unverified.append('gearhead_power_rating')
        if speed_limit is None:
            unverified.append('input_speed_rating')
        max_temperature = motor.get('max_winding_temperature_c')
        if theta is None or max_temperature is None:
            unverified.append('winding_temperature_limit')
        if theta is not None:
            thermal = {'winding_temperature_c': theta, 'max_winding_temperature_c': max_temperature}
            if max_temperature is not None and theta > max_temperature:
                failures.append('winding_temperature_above_limit')
        reports.append(dict(id=case['id'], duty=duty, speed_rpm=case['speed_rpm'],
                            load_torque_nm=case['load_torque_nm'], steady_speed_rpm=point['speed_rpm'],
                            current_a=point['current_a'], current_fraction_of_stall=current_fraction,
                            thermal=thermal,
                            available_torque_nm=cap, margin_nm=cap - case['load_torque_nm'],
                            efficiency=point['efficiency'], failures=failures, unverified_checks=unverified,
                            status='failed' if failures else 'verification_pending'))
    return reports


def drive(motor, assumptions):
    """Map the sourced nameplate onto the verified startup solver's motor record.

    Stall torque, no-load speed and the continuous limit are the source's figures. The
    braking limit is derived, not invented: at zero speed a full reverse armature current
    V/R produces exactly the stall torque. Rotor inertia and controller gain are declared
    assumptions - the source does not publish them - and are kept out of the sourced claim.
    """
    for key in ('rotor_inertia_kg_m2', 'controller_gain_nms'):
        value = assumptions.get(key)
        if key == 'rotor_inertia_kg_m2' and value is None:
            continue  # a sourced rotor inertia may come from the motor record itself
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError('Invalid drive assumption ' + key)
    inertia = assumptions.get('rotor_inertia_kg_m2', motor.get('rotor_inertia_kg_m2'))
    mode = assumptions.get('rotor_inertia_mode', 'coupled')
    if mode not in ('coupled', 'mechanism_only'):
        raise ValueError('Unsupported rotor_inertia_mode')
    if mode == 'mechanism_only':
        inertia = 0.
    if type(inertia) not in (int, float) or not math.isfinite(inertia) or inertia < 0:
        raise ValueError('No sourced or declared rotor inertia')
    record = dict(stall_torque_nm=motor['stall_torque_nm'], no_load_rpm=motor['no_load_speed_rpm'],
                  intrinsic_stall_torque_nm=envelope(motor)['intrinsic_stall_torque_nm'],
                  max_output_power_w=motor.get('gear', {}).get('max_intermittent_power_w'),
                  continuous_torque_nm=motor['continuous_torque_nm'], brake_torque_nm=motor['stall_torque_nm'],
                  gain_nms=assumptions['controller_gain_nms'], rotor_inertia_kg_m2=inertia)
    fraction = assumptions.get('spinup_current_fraction')
    if fraction is not None:
        if type(fraction) not in (int, float) or not math.isfinite(fraction) or not 0 < fraction <= 1:
            raise ValueError('spinup_current_fraction must be in (0, 1]')
        # Apply the current ceiling independently of the intrinsic line and gear limits.
        limited = max(0., motor['torque_per_ampere_nm'] * (fraction * motor['stall_current_a'] - motor['no_load_current_a']))
        if limited <= 0:
            raise ValueError('The declared current fraction cannot even cover the no-load draw')
        record['stall_torque_nm'] = min(record['stall_torque_nm'], limited)
        record['brake_torque_nm'] = min(record['brake_torque_nm'], limited)
        # The published continuous limit (10 kg·cm) is a gearbox load limit - it draws about
        # 72 % of stall current. Under a current-limited drive the effective continuous
        # capability is the smaller of the two, which is derived here, not invented.
        record['continuous_torque_nm'] = min(record['continuous_torque_nm'], limited)
        record['current_limited_fraction'] = fraction
    return record


def current_history(motor, rows):
    """Armature current over a trajectory: torque-proportional above the no-load draw."""
    return [abs(row['applied_torque_nm']) / motor['torque_per_ampere_nm'] + motor['no_load_current_a']
            for row in rows]


def startup(motor, graph, case, spec, assumptions):
    """Coupled transient: the sourced motor driving a compiled mechanism to speed.

    Reuses the verified startup solver, then couples the electrical side: the applied torque
    history becomes a current history, gated in the steady tail, where the manufacturer's
    current guideline applies. The transient peak is reported, not gated: accelerating from
    rest needs current, and the source's warning is about sustained stall. The steady tail is
    compared against an independent quasi-static prediction - inverse dynamics of the same
    mechanism at the target speed - so the forward transient and the static model must agree.
    """
    from .actuation import startup as actuation_startup
    from .planar import Mechanism
    for key in ('quasi_samples', 'quasi_static_tolerance'):
        if type(spec.get(key)) not in (int, float) or not math.isfinite(spec[key]) or spec[key] <= 0:
            raise ValueError('Invalid startup spec field ' + key)
    model = drive(motor, assumptions)
    run = actuation_startup(graph, case, model, spec)
    rows = run['trajectory']
    currents = current_history(motor, rows)
    peak_fraction = max(currents) / motor['stall_current_a']
    peak_torque = max(abs(row['applied_torque_nm']) for row in rows)
    failures = set(f for f in run['failures'] if f != 'energy_residual')
    if assumptions.get('rotor_inertia_mode') == 'mechanism_only':
        failures.add('rotor_inertia_omission_unverified')
    gear = motor.get('gear', {})
    peak_input_rpm = max(abs(row['omega_rad_s']) for row in rows) / SPEED * gear.get('ratio', 1.)
    if any(peak_input_rpm > gear[k] for k in ('max_continuous_input_speed_rpm', 'max_motor_speed_rpm')
           if k in gear):
        failures.add('input_speed_above_limit')
    transmitted = [row['applied_torque_nm'] - model['rotor_inertia_kg_m2'] * row['alpha_rad_s2']
                   for row in rows]
    output_peak = max(map(abs, transmitted))
    if output_peak > gear.get('max_intermittent_torque_nm', math.inf):
        failures.add('transmitted_torque_above_gearhead_limit')
    output_power_peak = max(abs(torque * row['omega_rad_s']) for torque, row in zip(transmitted, rows))
    if output_power_peak > gear.get('max_intermittent_power_w', math.inf):
        failures.add('transmitted_power_above_gearhead_limit')
    # The energy gate applies to the delivered (refined) trajectory; the coarse run is a
    # convergence preview whose residual scales with its step, and the refinement-delta gate
    # already covers convergence.
    if run['refined']['summary']['max_energy_balance_error_j'] > spec['max_energy_error_j']:
        failures.add('energy_residual')
    if peak_torque > motor['instantaneous_torque_nm']:
        failures.add('above_instantaneous_limit')
    # Whole-revolution steady accounting. E056's last-20 % window was not a whole number of
    # revolutions and misreported the steady load; steady state is instead measured over every
    # complete revolution after the speed first reaches the target. A mechanism whose speed
    # never reaches the target has no steady state to account for.
    target = case['rpm'] * SPEED
    settled = next((i for i, row in enumerate(rows) if row['omega_rad_s'] >= target), None)
    steady_peak = steady_fraction = agreement = None
    revolution_currents = []
    if settled is None:
        failures.add('never_reached_target_speed')
    else:
        settled_rows = rows[settled:]
        settled_currents = currents[settled:]
        theta0 = settled_rows[0]['theta_rad']
        complete = int((settled_rows[-1]['theta_rad'] - theta0) / (2 * math.pi))
        if complete < 1:
            failures.add('no_complete_revolutions_after_settling')
        else:
            for k in range(complete):
                low, high = theta0 + 2 * math.pi * k, theta0 + 2 * math.pi * (k + 1)
                peak_torque_k = max(abs(row['applied_torque_nm']) for row in settled_rows
                                    if low <= row['theta_rad'] < high)
                revolution_currents.append(
                    (motor['no_load_current_a'] + peak_torque_k / motor['torque_per_ampere_nm'])
                    / motor['stall_current_a'])
            steady_peak = max(abs(row['applied_torque_nm']) for row in settled_rows
                              if row['theta_rad'] < theta0 + 2 * math.pi * complete)
            steady_fraction = max(revolution_currents)
    quasi = Mechanism({**graph, 'loads': case['loads']}).simulate(case['rpm'], int(spec['quasi_samples']))
    quasi_peak = max(0., max(row['driver_torque_nm'] for row in quasi['rows'][:-1]))
    max_temperature = motor.get('max_winding_temperature_c')
    if revolution_currents:
        agreement = abs(steady_peak - quasi_peak) / max(quasi_peak, 1e-12)
        if agreement > spec['quasi_static_tolerance']:
            failures.add('quasi_static_disagreement')
        if steady_fraction > motor['stall_current_fraction']:
            failures.add('steady_current_above_guideline')
    peak_temperature = winding_temperature(motor, max(currents))
    if revolution_currents:
        # The steady winding gate applies to the whole-revolution steady current; the spin-up
        # peak is covered by the adiabatic bound, exactly as the current guideline is.
        peak_temperature = winding_temperature(motor, max(revolution_currents) * motor['stall_current_a'])
        if peak_temperature is not None and max_temperature is not None and peak_temperature > max_temperature:
            failures.add('steady_winding_temperature_above_limit')
    # Transient winding temperature, adiabatic bound: the run is seconds against a sourced
    # winding time constant of tens of seconds, so the steady-state gate does not describe it.
    # The winding capacitance is derived from the sourced time constant and thermal resistance.
    adiabatic_temperature = None
    if all(k in motor for k in ('winding_time_constant_s', 'thermal_resistance_winding_housing_k_per_w')):
        times = [row['time_s'] for row in rows]
        dt = (times[-1] - times[0]) / (len(times) - 1)
        energy = sum(c * c * motor['resistance_ohm'] * dt for c in currents)
        capacitance = motor['winding_time_constant_s'] / motor['thermal_resistance_winding_housing_k_per_w']
        adiabatic_temperature = motor.get('ambient_temperature_c', 25.) + energy / capacitance
        if max_temperature is not None and adiabatic_temperature > max_temperature:
            failures.add('transient_winding_temperature_above_limit')
    result = dict(case=case['id'], failures=sorted(failures), revolutions=run['refined']['revolutions'],
                status='failed' if failures else 'verification_pending',
                unverified_checks=['controller_ratings', 'braking_capacity', 'overload_duration',
                                   'radial_axial_load_ratings'],
                final_rpm=run['refined']['final_rpm'], peak_current_fraction=peak_fraction,
                steady_current_fraction=steady_fraction, steady_torque_nm=steady_peak,
                settled_revolutions=len(revolution_currents), peak_torque_nm=peak_torque,
                peak_winding_temperature_c=peak_temperature,
                transient_winding_temperature_c=adiabatic_temperature,
                quasi_static_peak_nm=quasi_peak, quasi_static_current_fraction=
                (motor['no_load_current_a'] + quasi_peak / motor['torque_per_ampere_nm']) / motor['stall_current_a'],
                quasi_static_agreement_fraction=agreement, summary=run['refined']['summary'],
                peak_transmitted_torque_nm=output_peak, peak_transmitted_power_w=output_power_peak,
                peak_input_speed_rpm=peak_input_rpm, reflected_rotor_inertia_kg_m2=model['rotor_inertia_kg_m2'],
                coarse=run['coarse'], refinement_delta=run['refinement_delta'])
    if spec.get('record_trajectory'):
        result['trajectory'] = [
            {**row, 'current_a': current, 'transmitted_torque_nm': torque,
             'rotor_acceleration_torque_nm': model['rotor_inertia_kg_m2'] * row['alpha_rad_s2']}
            for row, torque, current in zip(rows, transmitted, currents)]
    return result


def build(request, out):
    start = time.perf_counter()
    motor = gearmotor(request['motor'])
    try:
        if 'gear' in request:
            motor = reflect(motor, request['gear'])
    except ValueError as exc:
        report = dict(schema_version=1, rejected={'reason': str(exc), 'gear': request.get('gear')},
                      source_sha256=digest(Path(__file__).read_bytes().replace(b'\r\n', b'\n')),
                      wall_s=time.perf_counter() - start,
                      limitations=['The declared motor/gearhead combination is rejected fail-closed '
                                   'before any simulation: a gate that cannot be met is not evidence.'])
        if out is not None:
            out = Path(out)
            out.mkdir(parents=True, exist_ok=False)
            (out / 'screen.json').write_bytes(canonical(report))
        return report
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
    # Voltage scaling must land back on the working record at the rated voltage (the record
    # may already be reflected through a declared gearhead). Published nameplates are rounded,
    # so the identity holds at the declared rounding tolerance, not machine precision.
    rounding = request.get('nameplate_rounding_tolerance', 1e-3)
    rated = envelope(motor, motor['nominal_voltage_v'])
    for key in ('stall_torque_nm', 'no_load_speed_rpm'):
        if not math.isclose(rated[key], motor[key], rel_tol=rounding):
            raise ValueError('Rated-voltage envelope does not reproduce the nameplate ' + key)
    if not math.isclose(rated['stall_current_a'], motor['stall_current_a'], rel_tol=rounding):
        raise ValueError('Rated-voltage stall current does not reproduce the nameplate')
    # Implied drivetrain efficiency: motor-shaft electrical constants (SI torque equals
    # back-emf) referred through the gearbox against the nameplate stall torque. Diagnostic;
    # skipped when a gearhead with a sourced efficiency is already declared.
    implied = None
    if 'gear' not in request and 'gear_ratio' in motor:
        omega_motor = line['no_load_speed_rpm'] * SPEED * motor['gear_ratio']
        kt_motor = (line['voltage_v'] - motor['no_load_current_a'] * motor['resistance_ohm']) / omega_motor
        net_motor_torque = kt_motor * (motor['stall_current_a'] - motor['no_load_current_a'])
        implied = motor['stall_torque_nm'] / (net_motor_torque * motor['gear_ratio'])
    transient = request.get('transient')
    run = None
    transients = []
    if transient:
        from .compiler import compile_chain
        graph, _, _ = compile_chain(transient['graph']['radius_m'], transient['graph']['rod_m'],
                                    transient['graph']['ratios'], transient['graph']['geometry'])
        variants = transient.get('variants') or [{'id': 'declared', 'assumptions': transient['assumptions']}]
        for variant in variants:
            spec = {**transient['spec'], **variant.get('integration', {})}
            try:
                result = startup(motor, graph, transient['case'], spec, variant['assumptions'])
            except (ValueError, ArithmeticError, RuntimeError) as exc:
                result = {'status': 'numerical_failure', 'failures': ['transient_not_solved'],
                          'error': str(exc), 'integrator': spec.get('integrator', 'RK4')}
            result['variant'] = variant['id']
            transients.append(result)
        run = transients[-1]
    sources = ('actuation.py', 'compiler.py', 'drive_limits.py', 'electromech.py', 'forward.py', 'planar.py')
    source_hashes = {name: digest(Path(__file__).with_name(name).read_bytes().replace(b'\r\n', b'\n'))
                     for name in sources}
    report = dict(schema_version=1, motor=motor, voltage_scale_check='nameplate reproduced at rated voltage',
                  identity_check=identity, implied_drivetrain_efficiency=implied,
                  cases=screen(motor, request['cases']), transient=run, transients=transients,
                  source_sha256=source_hashes['electromech.py'], sources_sha256=source_hashes,
                  wall_s=time.perf_counter() - start,
                  limitations=['Constant friction torque and a linear torque-speed line; no winding inductance, brush drop, temperature rise or duty-cycle thermal model.',
                               'Stall torque and current are the source extrapolations, which the manufacturer warns are not sustainable operating points.',
                               'The current guideline is the manufacturer recommendation, not a measured thermal limit.',
                               'Implied drivetrain efficiency assumes SI torque and back-emf constants are equal and an ideal gearbox; it is diagnostic only.']
                  + (['Proportional speed control with quasi-static current and a symmetric braking assumption. '
                      'The controller hardware, braking energy sink and admissible overload durations lack limits.',
                      'The output-referred transient uses ideal inertia reflection and a constant motoring efficiency. '
                      'Transmitted torque subtracts reflected rotor acceleration from the output-referred motor torque.']
                     if run else []))
    if out is not None:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=False)
        (out / 'request.json').write_bytes(canonical(request))
        (out / 'screen.json').write_bytes(canonical(report))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    result = build(json.loads(args.request.read_bytes()), args.out)
    for case in result.get('cases', []):
        print(case['id'], case['failures'])
    if 'rejected' in result:
        print(result['rejected']['reason'])
