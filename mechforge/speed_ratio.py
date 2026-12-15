"""Signed speed ratios and prescribed-speed evaluation horizons."""
from fractions import Fraction
import math


class HorizonError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def ratio(value):
    """JSON integer or numerator/denominator object is exact; JSON float is real."""
    if type(value) is int:
        result = Fraction(value)
    elif type(value) is float:
        result = value
    elif (isinstance(value, dict) and value.keys() == {'numerator', 'denominator'}
          and all(type(part) is int for part in value.values()) and value['denominator'] > 0):
        result = Fraction(value['numerator'], value['denominator'])
    else:
        raise ValueError('Expected an integer, real or exact numerator/denominator speed ratio')
    try:
        number = float(result)
    except OverflowError as exc:
        raise ValueError('Speed ratio lies outside numerical range') from exc
    if not math.isfinite(number) or number == 0:
        raise ValueError('Speed ratio must be finite and nonzero')
    return result


def window(graph, rpm, samples_per_cycle, duration_s=None):
    """Resolve the whole graph period or a declared duration and price its sample budget."""
    speeds = {graph['driver_body']: Fraction(1)}
    for joint in graph['joints']:
        if joint['kind'] == 'angle_ratio':
            speeds[joint['b']] = speeds[joint['a']] * ratio(joint.get('declared_ratio', joint['ratio']))
    periodic = all(isinstance(speed, Fraction) for speed in speeds.values())
    if periodic:
        revolutions = math.lcm(*(speed.denominator for speed in speeds.values()))
    else:
        if duration_s is None:
            raise HorizonError('insufficient_data', 'Real speed ratios require an explicit simulation_duration_s')
        revolutions = duration_s * (rpm / 60)
        if not math.isfinite(revolutions) or revolutions <= 0:
            raise HorizonError('unsupported', 'Duration and rpm produce an unrepresentable motor travel')
    try:
        cycles = [float(abs(speed) * revolutions) for speed in speeds.values()]
    except OverflowError as exc:
        raise HorizonError('budget_exhausted', 'Sample budget exceeded') from exc
    largest = max(cycles)
    if not math.isfinite(largest) or largest > 3600 / samples_per_cycle:
        raise HorizonError('budget_exhausted', 'Sample budget exceeded')
    samples = max(72, math.ceil(samples_per_cycle * largest))
    return {'motor_revolutions': revolutions, 'periodic': periodic}, samples
