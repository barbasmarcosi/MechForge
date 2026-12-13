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
    E, d, rho, L = s['young_pa'], s['diameter_m'], s['density_kg_m3'], s['length_m']
    closed = [(k * math.pi / L) ** 2 * math.sqrt(E * (math.pi * d ** 4 / 64) / (rho * math.pi * d * d / 4)) for k in (1, 2, 3)]
    ross = []  # at rest forward/backward pairs coincide; keep one value per pair
    for w in sorted(out['modal_speed0']['wn_rad_s']):
        if not ross or abs(w - ross[-1]) > 1e-6 * w:
            ross.append(w)
    refs = {'native_eb_fe_rad_s': native, 'closed_form_pinned_eb_rad_s': closed if not spec['disks'] else None}
    mass_check = None
    for c in spec['checks']:
        kind = c['kind']
        if kind in ('rest_frequency_vs_closed_form', 'rest_frequency_vs_native_fe'):
            i = c['mode'] - 1; ref = (closed if kind.endswith('closed_form') else native)[i]
            rel = abs(ross[i] - ref) / ref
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
