"""Nominal Euler–Bernoulli cross-section screen for the placed stepped shaft."""
import math

from scipy.optimize import brentq


def screen(zones_mm, support_centres_mm, request):
    """Evaluate actual circular diameters with the archived single radial mesh load."""
    span = request['span_m']
    origin = support_centres_mm[0]
    if not math.isclose((support_centres_mm[1] - origin)*1e-3, span, abs_tol=1e-12):
        raise ValueError('CAD bearing span differs from the shaft load case')
    load, = request['radial_loads']
    station, magnitude = load['x_m'], math.hypot(*load['force_n'])
    if not 0 < station < span or not magnitude:
        raise ValueError('Expected a nonzero interior radial point load')
    applied = [(case['x_m'], case['torque_nm']) for case in request['torques']]
    if not math.isclose(sum(t for _, t in applied), 0., abs_tol=1e-10):
        raise ValueError('Expected balanced applied torques')
    cuts = sorted({0., span, station, *[x for x, _ in applied],
                   *((x-origin)*1e-3 for _, a, b, _ in zones_mm for x in (a, b)
                     if origin < x < support_centres_mm[1])})
    ra = magnitude * (span-station)/span
    young = request['young_pa']

    def moment(x):
        return ra*x - magnitude*max(0., x-station)

    sections = []
    peak = None
    for left, right in zip(cuts, cuts[1:]):
        mid = (left + right)/2
        world = origin + mid*1000
        name, diameter = next((name, d*1e-3) for name, lo, hi, d in zones_mm if lo <= world <= hi)
        stiffness = young * math.pi*diameter**4/64
        k0 = moment(left)/stiffness
        rate = (moment(right)-moment(left)) / (right-left)/stiffness
        sections.append((left, right, k0, rate))
        torque = abs(sum(t for x, t in applied if x < mid))
        for x in (left, right):
            bending = 32*moment(x)/(math.pi*diameter**3)
            shear = 16*torque/(math.pi*diameter**3)
            stress = math.hypot(bending, math.sqrt(3)*shear)
            if peak is None or stress > peak['von_mises_pa']:
                peak = {'zone': name, 'station_m': x, 'diameter_m': diameter,
                        'bending_pa': bending, 'torsional_shear_pa': shear, 'von_mises_pa': stress}

    def curvature_integrals(x):
        area = first_moment = 0.
        for a, b, k0, rate in sections:
            h = min(x, b)-a
            if h <= 0:
                break
            local_area = k0*h+rate*h*h/2
            area += local_area
            first_moment += a*local_area+k0*h*h/2+rate*h**3/3
        return area, first_moment

    area, first = curvature_integrals(span)
    rotation = first/span-area
    # Under one nonzero radial point load, curvature has one sign throughout the span.
    extremum = brentq(lambda x: rotation + curvature_integrals(x)[0], 0., span)
    area, first = curvature_integrals(extremum)
    deflection = abs(extremum*(rotation+area)-first)
    return {'model': 'piecewise circular Euler-Bernoulli beam, nominal bend and torsion',
            'peak_nominal_stress': peak, 'peak_deflection_m': deflection,
            'peak_deflection_station_m': extremum}
