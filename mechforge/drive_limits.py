"""Shared motoring characteristic and independent drivetrain limits, in SI."""
import math

RAD_S_PER_RPM = 2 * math.pi / 60


def motoring_torque(omega, line_stall, no_load_omega, torque_limit, power_limit=None):
    """Clip the intrinsic torque-speed line without changing its slope."""
    speed = abs(omega)
    available = max(0., line_stall * (1. - speed / no_load_omega))
    if power_limit is not None and speed > 0:
        torque_limit = min(torque_limit, power_limit / speed)
    return min(available, torque_limit)
