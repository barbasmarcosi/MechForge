"""E020: rotordynamics with ROSS (structural profile) cross-checked by an independent beam model.

ROSS (Timoshenko shaft elements, rotary inertia, gyroscopic coupling, bearing elements) supplies
natural frequencies at rest, the Campbell diagram and 1X critical speeds. MechForge checks them
against references it computes itself:
- closed-form pinned-pinned Euler-Bernoulli frequencies (n*pi/L)^2 * sqrt(EI/(rho*A)) for a plain shaft;
- an independent planar Euler-Bernoulli finite-element eigenproblem (consistent shaft mass, disk
  mass and diametral inertia, bearing springs), solved here with NumPy/SciPy;
- qualitative gyroscopic behaviour: the backward branch of a mode with disk tilt must fall and the
  forward branch rise with speed; the 1X crossing of a mode without disk tilt must match its rest
  frequency.
Beam-model differences (shear, shaft rotary inertia) are why tolerances are percent-level inputs.
"""
import math

import numpy as np
from scipy.linalg import eigh

from .backends import run_worker


def native_eb_modes(shaft, disks, bearings, count):
    """Planar EB beam FE natural frequencies (rad/s) with point disks and translational bearing springs."""
    n = shaft['elements']; L = shaft['length_m'] / n; E = shaft['young_pa']; d = shaft['diameter_m']
    A = math.pi * d * d / 4; I = math.pi * d ** 4 / 64; rho = shaft['density_kg_m3']
    K = np.zeros((2 * n + 2, 2 * n + 2)); M = np.zeros_like(K)
    ke = E * I / L ** 3 * np.array([[12, 6 * L, -12, 6 * L], [6 * L, 4 * L * L, -6 * L, 2 * L * L],
                                    [-12, -6 * L, 12, -6 * L], [6 * L, 2 * L * L, -6 * L, 4 * L * L]])
    me = rho * A * L / 420 * np.array([[156, 22 * L, 54, -13 * L], [22 * L, 4 * L * L, 13 * L, -3 * L * L],
                                       [54, 13 * L, 156, -22 * L], [-13 * L, -3 * L * L, -22 * L, 4 * L * L]])
    for e in range(n):
        K[2 * e:2 * e + 4, 2 * e:2 * e + 4] += ke; M[2 * e:2 * e + 4, 2 * e:2 * e + 4] += me
    for dk in disks:
        M[2 * dk['node'], 2 * dk['node']] += dk['mass_kg']; M[2 * dk['node'] + 1, 2 * dk['node'] + 1] += dk['Id_kg_m2']
    for b in bearings:
        K[2 * b['node'], 2 * b['node']] += b['stiffness_n_m']
    w2 = eigh(K, M, eigvals_only=True)
    return [float(math.sqrt(max(x, 0.))) for x in w2[:count]]


def _timoshenko_element(L, E, G, rho, A, I, kappa, rotary_sign):
    """Friedman-Kosmatka (1993) Timoshenko element: stiffness, translational and rotary consistent mass.

    rotary_sign scales the rotary inertia: +1 at rest; -1 for forward synchronous whirl of a solid round
    shaft, where the gyroscopic moment (polar 2*rho*I) outweighs the diametral rotary inertia rho*I.
    """
    p = 12 * E * I / (kappa * G * A * L * L); q = 1 + p
    k = E * I / (q * L ** 3) * np.array([[12, 6 * L, -12, 6 * L], [6 * L, (4 + p) * L * L, -6 * L, (2 - p) * L * L],
                                         [-12, -6 * L, 12, -6 * L], [6 * L, (2 - p) * L * L, -6 * L, (4 + p) * L * L]])
    m1 = 70 * p * p + 147 * p + 78; m2 = (35 * p * p + 77 * p + 44) * L / 4; m3 = 35 * p * p + 63 * p + 27
    m4 = (35 * p * p + 63 * p + 26) * L / 4; m5 = (7 * p * p + 14 * p + 8) * L * L / 4; m6 = (7 * p * p + 14 * p + 6) * L * L / 4
    mt = rho * A * L / (210 * q * q) * np.array([[m1, m2, m3, -m4], [m2, m5, m4, -m6], [m3, m4, m1, -m2], [-m4, -m6, -m2, m5]])
    r1 = (15 * p - 3) * L; r2 = (10 * p * p + 5 * p + 4) * L * L; r3 = (5 * p * p - 5 * p - 1) * L * L
    mr = rho * I / (30 * q * q * L) * np.array([[36, -r1, -36, -r1], [-r1, r2, r1, r3], [-36, r1, 36, r1], [-r1, r3, r1, r2]])
    return k, mt + rotary_sign * mr


def native_timoshenko_modes(shaft, disks, bearings, count, forward_whirl=False):
    """Planar Timoshenko FE (Cowper shear coefficient for a solid circle, as ROSS's default).

    forward_whirl=False: natural frequencies at rest (rad/s). True: forward synchronous critical speeds,
    with shaft rotary inertia counted as -rho*I and each disk's diametral inertia as Id - Ip.
    """
    n = shaft['elements']; L = shaft['length_m'] / n; E = shaft['young_pa']; nu = shaft['poisson']; d = shaft['diameter_m']
    A = math.pi * d * d / 4; I = math.pi * d ** 4 / 64; rho = shaft['density_kg_m3']; G = E / (2 * (1 + nu))
    kappa = 6 * (1 + nu) / (7 + 6 * nu)
    ke, me = _timoshenko_element(L, E, G, rho, A, I, kappa, -1. if forward_whirl else 1.)
    K = np.zeros((2 * n + 2, 2 * n + 2)); M = np.zeros_like(K)
    for e in range(n):
        K[2 * e:2 * e + 4, 2 * e:2 * e + 4] += ke; M[2 * e:2 * e + 4, 2 * e:2 * e + 4] += me
    for dk in disks:
        M[2 * dk['node'], 2 * dk['node']] += dk['mass_kg']
        M[2 * dk['node'] + 1, 2 * dk['node'] + 1] += dk['Id_kg_m2'] - (dk['Ip_kg_m2'] if forward_whirl else 0.)
    for b in bearings:
        K[2 * b['node'], 2 * b['node']] += b['stiffness_n_m']
    if not forward_whirl:
        w2 = eigh(K, M, eigvals_only=True)
    else:  # M may be indefinite: solve K x = w^2 M x as M x = (1/w^2) K x with K positive definite
        mu = eigh(M, K, eigvals_only=True); w2 = sorted(1 / m for m in mu if m > 0)
    return [float(math.sqrt(max(x, 0.))) for x in w2[:count]]


def search(spec):
    keys = {'shaft', 'disks', 'bearings', 'modes', 'campbell_speeds_rad_s', 'campbell_frequencies', 'tolerances',
            'checks', 'timeout_s'}
    if set(spec) != keys:
        raise ValueError('rotor_modal spec: ' + ', '.join(sorted(keys)))
    s = spec['shaft']
    if type(s['elements']) is not int or not 4 <= s['elements'] <= 200:
        raise ValueError('shaft elements must be 4..200')
    limitations = ['Uniform solid shaft, rigid disks, isotropic linear bearings without cross-coupling; no '
                   'foundation, fluid film, seals, unbalance response or stability margins evaluated.',
                   'Material constants, bearing stiffness and disk geometry are assumed inputs; frequencies are '
                   'design estimates, not measured rotor data.']
    payload = {k: spec[k] for k in ('shaft', 'disks', 'bearings', 'modes', 'campbell_speeds_rad_s', 'campbell_frequencies')}
    run = run_worker('structural', 'ross_rotor.py', payload, spec['timeout_s'])
    if run['status'] != 'executed':
        return {'schema_version': 1, 'backend': {}, 'worker_run': run,
                'summary': {'status': 'backend_' + run['status'], 'failed_checks': []}, 'limitations': limitations}
    out = run.pop('output'); checks = []
    def gate(name, value, limit, ok):
        checks.append({'check': name, 'value': value, 'limit': limit, 'passed': bool(ok)})
    tol = spec['tolerances']
    # disks seen by the native model: use ROSS's own disk mass properties (geometry -> mass is not under test)
    ndisks = [{'node': d['node'], 'mass_kg': m, 'Id_kg_m2': i}
              for d, m, i in zip(spec['disks'], out['disk_mass_kg'], out['disk_Id_kg_m2'])]
    native = native_eb_modes(s, ndisks, spec['bearings'], spec['modes'])
    tdisks = [dict(dk, Ip_kg_m2=ip) for dk, ip in zip(ndisks, out['disk_Ip_kg_m2'])]
    timo = native_timoshenko_modes(s, tdisks, spec['bearings'], spec['modes'])
    timo_fwd = native_timoshenko_modes(s, tdisks, spec['bearings'], spec['modes'], forward_whirl=True)
    E, d, rho, L = s['young_pa'], s['diameter_m'], s['density_kg_m3'], s['length_m']
    closed = [(k * math.pi / L) ** 2 * math.sqrt(E * (math.pi * d ** 4 / 64) / (rho * math.pi * d * d / 4)) for k in (1, 2, 3)]
    ross = []  # at rest forward/backward pairs coincide; keep one value per pair
    for w in sorted(out['modal_speed0']['wn_rad_s']):
        if not ross or abs(w - ross[-1]) > 1e-6 * w:
            ross.append(w)
    refs = {'native_eb_fe_rad_s': native, 'closed_form_pinned_eb_rad_s': closed if not spec['disks'] else None,
            'native_timoshenko_fe_rad_s': timo, 'native_timoshenko_forward_critical_rad_s': timo_fwd}
    mass_check = None
    for c in spec['checks']:
        kind = c['kind']
        if kind in ('rest_frequency_vs_closed_form', 'rest_frequency_vs_native_fe'):
            i = c['mode'] - 1; ref = (closed if kind.endswith('closed_form') else native)[i]
            rel = abs(ross[i] - ref) / ref
            gate('%s:mode%d' % (kind, c['mode']), rel, c['tolerance_rel'], rel <= c['tolerance_rel'])
        elif kind == 'rest_frequency_vs_native_timoshenko':
            i = c['mode'] - 1; rel = abs(ross[i] - timo[i]) / timo[i]
            gate('%s:mode%d' % (kind, c['mode']), rel, c['tolerance_rel'], rel <= c['tolerance_rel'])
        elif kind == 'forward_critical_vs_native_timoshenko':
            i = c['mode'] - 1; crit = out['critical_speeds']['wn_rad_s']
            near = min(crit, key=lambda w: abs(w - timo_fwd[i])); rel = abs(near - timo_fwd[i]) / timo_fwd[i]
            gate('%s:mode%d' % (kind, c['mode']), rel, c['tolerance_rel'], rel <= c['tolerance_rel'])
        elif kind == 'critical_speed_matches_rest_frequency':
            i = c['mode'] - 1; crit = out['critical_speeds']['wn_rad_s']
            near = min(crit, key=lambda w: abs(w - ross[i])); rel = abs(near - ross[i]) / ross[i]
            gate('%s:mode%d' % (kind, c['mode']), rel, c['tolerance_rel'], rel <= c['tolerance_rel'])
        elif kind == 'gyroscopic_split':
            wd = np.array(out['campbell']['wd_rad_s']); b, f = c['backward_column'], c['forward_column']
            ok = bool(np.all(np.diff(wd[:, b]) < 0) and np.all(np.diff(wd[:, f]) > 0))
            gate('gyroscopic_split:columns%d,%d' % (b, f), [wd[0, b], wd[-1, b], wd[0, f], wd[-1, f]], 'backward falls, forward rises', ok)
        else:
            raise ValueError('unknown check')
    failed = [c['check'] for c in checks if not c['passed']]
    return {'schema_version': 1, 'backend': out['backend'], 'worker_run': run, 'ross': out, 'references': refs,
            'ross_rest_frequencies_rad_s': ross, 'checks': checks,
            'summary': {'status': 'checks_passed' if not failed else 'checks_failed', 'failed_checks': failed},
            'limitations': limitations}
