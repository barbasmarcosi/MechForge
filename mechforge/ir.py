"""E021: typed-port component IR with branching, compiled to the planar graph (SI units).

A design is a list of components and a list of connections between their ports. Port types:
- rotary: a shaft angle. One rotary output may feed several inputs (branching: several gear stages or
  cranks on one shaft). Rotary connections must form a tree rooted at the single motor.
- pin: a moving joint centre (crank pin, rod end). Exactly one consumer.
- linear: a functional output (a slider). Never an input; each one is named and measured.

Components (params in SI):
  motor        out rotary 'shaft'                       position_m [x, y]
  gear_stage   in rotary 'in', out rotary 'out'        signed output/input speed ratio, position_m
  rotary_output in rotary 'in'                        exposes an existing shaft and its signed speed
  crank        in rotary 'shaft', out pin 'pin'        radius_m, phase_rad
  rod          in pin 'a', out pin 'b'                 length_m
  slider       in pin 'pin', out linear 'out'          axis_rad (line through the crank pivot upstream)
  yoke         in pin 'pin', out linear 'out'          axis_rad, slot_length_m, pin_diameter_m

Mass proxies are analytic: links as bars of width x thickness, slider as a box and shaft
rotors as discs. Density can be declared per physical component. The compiled graph is solved by
planar.Mechanism.
"""
import math
import numpy as np
from .planar import Mechanism
from .rotary_support import ROTARY_KINDS, spindle_properties, validate_profile
from .speed_ratio import ratio as speed_ratio

PORTS = {
    'motor': ({}, {'shaft': 'rotary'}),
    'gear_stage': ({'in': 'rotary'}, {'out': 'rotary'}),
    'rotary_output': ({'in': 'rotary'}, {}),
    'crank': ({'shaft': 'rotary'}, {'pin': 'pin'}),
    'rod': ({'a': 'pin'}, {'b': 'pin'}),
    'slider': ({'pin': 'pin'}, {'out': 'linear'}),
    'yoke': ({'pin': 'pin'}, {'out': 'linear'}),
    'rocker': ({'pin': 'pin'}, {}),
}
PARAMS = {'motor': {'position_m'}, 'gear_stage': {'ratio', 'position_m'}, 'crank': {'radius_m', 'phase_rad'},
          'rod': {'length_m'}, 'slider': {'axis_rad'}, 'yoke': {'axis_rad', 'slot_length_m', 'pin_diameter_m'},
          'rocker': {'pivot_m', 'length_m', 'branch'}, 'rotary_output': set()}


def _num(x, positive=False):
    if type(x) not in (int, float) or not math.isfinite(x) or (positive and x <= 0):
        raise ValueError('Expected a finite%s number' % (' positive' if positive else ''))
    return float(x)


def material_record(record):
    """Validate the explicitly identified density used by a typed body."""
    if (not isinstance(record, dict) or record.keys() != {'id', 'density_kg_m3', 'source'}
            or any(not isinstance(record[key], str) or not record[key].strip() for key in ('id', 'source'))):
        raise ValueError('Expected material identity, density_kg_m3 and source')
    _num(record['density_kg_m3'], True)
    return record


def check(design):
    """Type-check a design; return (components by id, source of each input, consumers of each output)."""
    comps = design['components']; ids = [c['id'] for c in comps]
    if not 2 <= len(comps) <= 24 or len(set(ids)) != len(ids) or any(not isinstance(i, str) or not i for i in ids):
        raise ValueError('Invalid component ids or count')
    byid = {c['id']: c for c in comps}
    materials = {}
    for c in comps:
        if c['kind'] not in PORTS: raise ValueError('Unknown component kind ' + str(c['kind']))
        if set(c['params']) != PARAMS[c['kind']]: raise ValueError(c['id'] + ': params must be ' + ', '.join(sorted(PARAMS[c['kind']])))
        if 'material' in c:
            if c['kind'] == 'rotary_output':
                raise ValueError('A rotary output marker has no physical material')
            record = material_record(c['material'])
            if materials.setdefault(record['id'], record) != record:
                raise ValueError('Material identity resolves to conflicting declarations')
        if 'spindle' in c:
            if c['kind'] not in ROTARY_KINDS:
                raise ValueError('Spindles require typed rotary bodies')
            validate_profile(c['spindle'])
    if [c['kind'] for c in comps].count('motor') != 1: raise ValueError('Exactly one motor required')
    source = {}; consumers = {}
    for e in design['connections']:
        (fa, fp), (ta, tp) = e['from'], e['to']
        if fa not in byid or ta not in byid: raise ValueError('Unknown component in connection')
        out_t = PORTS[byid[fa]['kind']][1].get(fp); in_t = PORTS[byid[ta]['kind']][0].get(tp)
        if out_t is None: raise ValueError('%s.%s is not an output port' % (fa, fp))
        if in_t is None: raise ValueError('%s.%s is not an input port' % (ta, tp))
        if out_t != in_t: raise ValueError('Port type mismatch: %s.%s (%s) -> %s.%s (%s)' % (fa, fp, out_t, ta, tp, in_t))
        if (ta, tp) in source: raise ValueError('Input %s.%s has two sources' % (ta, tp))
        source[(ta, tp)] = (fa, fp); consumers.setdefault((fa, fp), []).append((ta, tp))
    for c in comps:
        for p in PORTS[c['kind']][0]:
            if (c['id'], p) not in source: raise ValueError('Input %s.%s is not connected' % (c['id'], p))
        for p, t in PORTS[c['kind']][1].items():
            n = len(consumers.get((c['id'], p), []))
            if t == 'pin' and n != 1: raise ValueError('Pin %s.%s needs exactly one consumer' % (c['id'], p))
            if t == 'rotary' and n == 0: raise ValueError('Rotary output %s.%s drives nothing' % (c['id'], p))
    # The rotary graph must be a tree from the motor (each input has one source, so only cycles can break it).
    motor = next(c['id'] for c in comps if c['kind'] == 'motor')
    seen = set(); stack = [motor]
    while stack:
        cid = stack.pop()
        if cid in seen: raise ValueError('Cycle in the drive graph')
        seen.add(cid)
        for p in PORTS[byid[cid]['kind']][1]:
            stack.extend(t for t, _ in consumers.get((cid, p), []))
    if seen != set(ids): raise ValueError('Components not driven by the motor: ' + ', '.join(sorted(set(ids) - seen)))
    return byid, source, consumers, motor


def compile_design(design, material):
    """Return the planar graph, the functional outputs and per-output metadata used by the verifier."""
    byid, source, consumers, motor = check(design)
    fallback = _num(material['density_kg_m3'], True); w = _num(material['link_width_m'], True); t = _num(material['link_thickness_m'], True)
    rr = _num(material['rotor_radius_m'], True); rt = _num(material['rotor_thickness_m'], True)
    sw, sh, st = (_num(material[k], True) for k in ('slider_width_m', 'slider_height_m', 'slider_thickness_m'))
    bodies = []; joints = []; shafts = {}; outputs = []

    def density(cid):
        record = byid[cid].get('material')
        return record['density_kg_m3'] if record is not None else fallback

    def shaft_of(cid):  # (body, pivot xy, speed ratio to motor, phase offset) of the rotary source feeding cid
        return shafts[source[(cid, 'shaft' if byid[cid]['kind'] == 'crank' else 'in')][0]]

    order = [motor]; i = 0
    while i < len(order):
        cid = order[i]; i += 1
        for p in PORTS[byid[cid]['kind']][1]:
            order.extend(c for c, _ in consumers.get((cid, p), []) if c not in order)
    pins = {}
    for cid in order:
        c = byid[cid]; k = c['kind']; P = c['params']
        rho = density(cid)
        if k in ('motor', 'gear_stage'):
            if 'spindle' in c:
                disc, disc_i = spindle_properties(rr, rt, c['spindle'], rho)
            else:
                disc = rho * math.pi * rr * rr * rt
                disc_i = .5 * disc * rr * rr
        if k == 'motor':
            xy = [_num(v) for v in P['position_m']]
            bodies.append(dict(id=cid, pose=[*xy, 0.], mass_kg=disc, inertia_kg_m2=disc_i))
            joints.append(dict(kind='revolute', a='ground', b=cid, anchor_a_m=xy, anchor_b_m=[0., 0.]))
            shafts[cid] = (cid, xy, 1, 0.)
        elif k == 'gear_stage':
            ratio = speed_ratio(P['ratio'])
            up, uxy, uk, _ = shaft_of(cid); xy = [_num(v) for v in P['position_m']]
            if math.dist(xy, uxy) <= 0: raise ValueError(cid + ': stage shaft must not coincide with its input shaft')
            bodies.append(dict(id=cid, pose=[*xy, 0.], mass_kg=disc, inertia_kg_m2=disc_i))
            joints.append(dict(kind='revolute', a='ground', b=cid, anchor_a_m=xy, anchor_b_m=[0., 0.]))
            numeric = ratio.numerator if type(P['ratio']) is int else float(ratio)
            joint = dict(kind='angle_ratio', a=up, b=cid, ratio=numeric, offset_rad=0.)
            if isinstance(P['ratio'], dict):
                joint['declared_ratio'] = P['ratio']
            joints.append(joint)
            shafts[cid] = (cid, xy, uk * ratio, 0.)
        elif k == 'rotary_output':
            shaft, _, ratio, _ = shaft_of(cid)
            outputs.append(dict(id=cid, body=shaft, kind='rotary_output', cycles_per_motor_rev=float(ratio)))
        elif k == 'crank':
            r = _num(P['radius_m'], True); ph = _num(P['phase_rad']); up, xy, uk, _ = shaft_of(cid)
            m = rho * w * t * r; I = m * (r * r + w * w) / 12
            com = [xy[0] + r / 2 * math.cos(ph), xy[1] + r / 2 * math.sin(ph)]
            bodies.append(dict(id=cid, pose=[*com, ph], mass_kg=m, inertia_kg_m2=I))
            joints.append(dict(kind='revolute', a='ground', b=cid, anchor_a_m=xy, anchor_b_m=[-r / 2, 0.]))
            joints.append(dict(kind='angle_ratio', a=up, b=cid, ratio=1, offset_rad=ph))
            pins[(cid, 'pin')] = dict(body=cid, anchor=[r / 2, 0.], world=[xy[0] + r * math.cos(ph), xy[1] + r * math.sin(ph)],
                                      pivot=xy, radius=r, phase=ph, cycles=float(uk), chain=[cid])
        elif k == 'rod':
            L = _num(P['length_m'], True); src = pins[source[(cid, 'a')]]
            if 'rod' in src:
                raise ValueError('Serial rods require another constraint')
            pins[(cid, 'b')] = dict(src, rod=cid, length=L, chain=src['chain'] + [cid])
        elif k == 'yoke':
            src = pins[source[(cid, 'pin')]]
            if 'rod' in src:
                raise ValueError('Yoke requires a crank pin')
            length = _num(P['slot_length_m'], True)
            width = _num(P['pin_diameter_m'], True)
            if length < 2*src['radius'] + width or length >= sh or width >= sw:
                raise ValueError('Slot cannot contain pin sweep with positive outer ligaments')
            ax = _num(P['axis_rad'])
            u = np.array([math.cos(ax), math.sin(ax)])
            pivot = np.array(src['pivot'])
            center = pivot + ((src['world'] - pivot) @ u)*u
            gross, cut = rho*st*sw*sh, rho*st*width*length
            inertia = (gross*(sw*sw+sh*sh) - cut*(width*width+length*length))/12
            bodies.append(dict(id=cid, pose=[*center.tolist(), ax], mass_kg=gross-cut, inertia_kg_m2=inertia))
            joints.append(dict(kind='point_on_line', a=cid, b=src['body'], anchor_a_m=[0., 0.],
                               anchor_b_m=src['anchor'], axis_a=[0., 1.]))
            joints.append(dict(kind='prismatic', a='ground', b=cid, anchor_a_m=src['pivot'], anchor_b_m=[0., 0.],
                               axis_a=u.tolist(), relative_angle_rad=ax))
            outputs.append(dict(id=cid, body=cid, axis_world=u.tolist(), crank=src['body'], kind='yoke',
                                radius_m=src['radius'], phase_rad=src['phase'], pivot_m=src['pivot'],
                                cycles_per_motor_rev=src['cycles']))
        elif k == 'rocker':
            src = pins[source[(cid, 'pin')]]
            if 'rod' not in src:
                raise ValueError(cid + ': rocker needs a crank and a coupler upstream')
            if P['branch'] not in (-1, 1):
                raise ValueError(cid + ': branch must be -1 or 1')
            pivot = [_num(v) for v in P['pivot_m']]
            R = _num(P['length_m'], True)
            L = src['length']; rod = src['rod']; r = src['radius']
            pin = np.array(src['world']); rp = np.array(pivot)
            dvec = rp - pin; d = float(np.linalg.norm(dvec))
            if d <= 1e-9 or d >= L + R or d <= abs(L - R):
                raise ValueError(cid + ': no non-singular assembly at phase 0')
            u = dvec / d; x = (L * L - R * R + d * d) / (2 * d)
            h = math.sqrt(L * L - x * x); nperp = np.array([-u[1], u[0]])
            B = pin + x * u + P['branch'] * h * nperp
            mr = density(rod) * w * t * L
            bodies.append(dict(id=rod, pose=[*((pin + B) / 2).tolist(), math.atan2(*(B - pin)[::-1])],
                               mass_kg=mr, inertia_kg_m2=mr * (L * L + w * w) / 12))
            joints.append(dict(kind='revolute', a=src['body'], b=rod, anchor_a_m=src['anchor'], anchor_b_m=[-L / 2, 0.]))
            bodies.append(dict(id=cid, pose=[*((rp + B) / 2).tolist(), math.atan2(*(B - rp)[::-1])],
                               mass_kg=rho * w * t * R, inertia_kg_m2=rho * w * t * R * (R * R + w * w) / 12))
            joints.append(dict(kind='revolute', a=rod, b=cid, anchor_a_m=[L / 2, 0.], anchor_b_m=[R / 2, 0.]))
            joints.append(dict(kind='revolute', a='ground', b=cid, anchor_a_m=pivot, anchor_b_m=[-R / 2, 0.]))
            outputs.append(dict(id=cid, body=cid, kind='rocker', crank=src['body'], rod=rod, radius_m=r,
                                phase_rad=src['phase'], crank_pivot_m=src['pivot'], rocker_pivot_m=pivot,
                                coupler_m=L, rocker_len_m=R, branch=P['branch'],
                                cycles_per_motor_rev=src['cycles']))
        else:  # slider: closes the chain crank -> rod -> slider on a line through the crank pivot
            src = pins[source[(cid, 'pin')]]
            if 'rod' not in src: raise ValueError(cid + ': slider needs a crank and a rod upstream')
            ax = _num(P['axis_rad']); u = np.array([math.cos(ax), math.sin(ax)]); n = np.array([-u[1], u[0]])
            piv = np.array(src['pivot']); pin = np.array(src['world']); L = src['length']; r = src['radius']
            if L <= r: raise ValueError(cid + ': rod must exceed crank radius')
            s = float((pin - piv) @ u); h = float((pin - piv) @ n)
            x = s + math.sqrt(L * L - h * h); end = piv + x * u; mid = (pin + end) / 2; phi = math.atan2(*(end - pin)[::-1])
            rod = src['rod']; mr = density(rod) * w * t * L; Ir = mr * (L * L + w * w) / 12
            bodies.append(dict(id=rod, pose=[*mid.tolist(), phi], mass_kg=mr, inertia_kg_m2=Ir))
            joints.append(dict(kind='revolute', a=src['body'], b=rod, anchor_a_m=src['anchor'], anchor_b_m=[-L / 2, 0.]))
            ms = rho * sw * sh * st; Is = ms * (sw * sw + sh * sh) / 12
            bodies.append(dict(id=cid, pose=[*end.tolist(), ax], mass_kg=ms, inertia_kg_m2=Is))
            joints.append(dict(kind='revolute', a=rod, b=cid, anchor_a_m=[L / 2, 0.], anchor_b_m=[0., 0.]))
            joints.append(dict(kind='prismatic', a='ground', b=cid, anchor_a_m=piv.tolist(), anchor_b_m=[0., 0.],
                               axis_a=u.tolist(), relative_angle_rad=ax))
            outputs.append(dict(id=cid, body=cid, axis_world=u.tolist(), crank=src['chain'][0], rod=rod, radius_m=r, rod_m=L,
                                phase_rad=src['phase'], pivot_m=src['pivot'], cycles_per_motor_rev=src['cycles']))
    for body in bodies:
        component = byid[body['id']]
        record = component.get('material')
        if record is not None:
            body['material'] = dict(record)
        if 'spindle' in component:
            profile = component['spindle']
            body['spindle'] = {key: profile[key] for key in ('journal_radius_m', 'journal_length_m')}
    scale = max(.1, max(abs(v) for b in bodies for v in b['pose'][:2]))
    graph = dict(schema_version=1, bodies=bodies, joints=joints, driver_body=motor, length_scale_m=scale, gravity_m_s2=[0., -9.81], loads=[])
    return graph, outputs


def _pin_forces(graph, output, rows):
    """World force on the slider. The revolute residual is p_slider - p_rod."""
    offset = 0
    for joint in graph['joints']:
        if joint['kind'] == 'point_on_line' and joint['a'] == output['body']:
            # Slot normal is -u. The yoke is joint body a, so the force is +lambda*u.
            forces = np.outer([row['constraint_multipliers'][offset] for row in rows], output['axis_world'])
            if not np.isfinite(forces).all():
                raise ValueError('Nonfinite slot reaction')
            return forces
        if (joint['kind'], joint['a'], joint['b']) == ('revolute', output.get('rod'), output['body']):
            forces = np.array([row['constraint_multipliers'][offset:offset+2] for row in rows])
            if not np.isfinite(forces).all():
                raise ValueError('Nonfinite pin reaction')
            return forces
        offset += 2 if joint['kind'] in ('prismatic', 'revolute') else 1
    raise ValueError('Missing slider pin')


def _reference_force(o, bodies, gravity, rpm, load, theta):
    """Free bodies in the guide frame. Constant speed, positive closure root."""
    u = np.array(o['axis_world'])
    normal = np.array([-u[1], u[0]])
    angle = o['cycles_per_motor_rev'] * theta + o['phase_rad'] - math.atan2(u[1], u[0])
    speed2 = (o['cycles_per_motor_rev'] * rpm * math.pi / 30)**2
    s = o['radius_m'] * math.cos(angle)
    if o.get('kind') == 'yoke':
        return (bodies[o['body']]['mass_kg'] * (-speed2*s - gravity @ u) - load)*u
    h = o['radius_m'] * math.sin(angle)
    b = math.sqrt(o['rod_m']**2 - h*h)
    # Rod vector (b,-h), angular speed squared and angular acceleration.
    spin2 = speed2 * (s/b)**2
    alpha = h * (speed2 - spin2) / b
    acc = -speed2*s - b*spin2 + h*alpha
    fx = bodies[o['body']]['mass_kg'] * (acc - gravity @ u) - load
    rod = bodies[o['rod']]
    rx = rod['mass_kg'] * ((acc - speed2*s)/2 - gravity @ u)
    ry = rod['mass_kg'] * (-speed2*h/2 - gravity @ normal)
    # Moment about rod COM. End forces on rod are R+F and -F.
    fy = -(rod['inertia_kg_m2']*alpha + h*fx + (b*ry + h*rx)/2) / b
    return fx*u + fy*normal


def measure(graph, outputs, case, samples, *, screen_pins=False, horizon=None):
    """Measure outputs and driver torque over the declared motor travel."""
    m = Mechanism({**graph, 'loads': case['loads']})
    res = m.simulate(case['rpm'], samples, **(horizon or {}))
    rows = res['rows']
    revolutions = (horizon or {}).get('motor_revolutions', 1)
    report = {'peak_torque_nm': res['summary']['peak_abs_driver_torque_nm'], 'moving_mass_kg': float(sum(m.mass[::3])),
              'summary': res['summary'], 'outputs': {}}
    for o in outputs:
        if o.get('kind') == 'rotary_output':
            index = m.index[o['body']] + 2
            rpm = [row['v'][index] * 60 / (2 * math.pi) for row in rows]
            report['outputs'][o['id']] = {'speed_rpm': rpm[0], 'speed_range_rpm': [min(rpm), max(rpm)],
                                          'cycles_per_motor_rev': o['cycles_per_motor_rev']}
            continue
        if o.get('kind') == 'rocker':
            i = m.index[o['body']]
            ang = np.unwrap([r['q'][i + 2] for r in rows])
            w = np.array([r['v'][i + 2] for r in rows])
            crossings = sum(1 for a, b in zip(w[:-1], np.roll(w[:-1], -1)) if a > 0 >= b) / revolutions
            report['outputs'][o['id']] = {'stroke_rad': float(ang.max() - ang.min()),
                                          'peak_angular_speed_rad_s': float(np.abs(w).max()),
                                          'cycles_per_motor_rev': crossings, 'strokes_per_min': crossings * case['rpm']}
            continue
        i = m.index[o['body']]; u = np.array(o['axis_world'])
        x = np.array([np.dot(r['q'][i:i + 2], u) for r in rows]); v = np.array([np.dot(r['v'][i:i + 2], u) for r in rows])
        # Count maxima on the closed path and normalize to one motor revolution.
        crossings = sum(1 for a, b in zip(v[:-1], np.roll(v[:-1], -1)) if a > 0 >= b) / revolutions
        report['outputs'][o['id']] = {'stroke_m': float(x.max() - x.min()), 'peak_speed_m_s': float(np.abs(v).max()),
                                      'cycles_per_motor_rev': crossings, 'strokes_per_min': crossings * case['rpm']}
        if screen_pins:
            forces = _pin_forces(graph, o, rows)
            report['outputs'][o['id']]['peak_pin_force_n'] = float(np.linalg.norm(forces, axis=1).max())
    report['torque_rows'] = [r['driver_torque_nm'] for r in rows]
    return report


# ---------------------------------------------------------------------------------------------
# Independent check: closed-form slider-crank kinematics and an energy-method driver torque.
# It never uses the constraint Jacobian or the multipliers of planar.Mechanism.

def _poses(design_graph, outputs, theta):
    """World pose (x, y, angle) of every body at motor angle theta, from geometry alone."""
    poses = {}
    shaft_ratio = {design_graph['driver_body']: 1}
    for j in design_graph['joints']:  # angle_ratio joints listed after their upstream shaft
        if j['kind'] == 'angle_ratio' and j['b'] not in shaft_ratio:
            shaft_ratio[j['b']] = shaft_ratio[j['a']] * j['ratio']
    pivots = {j['b']: j['anchor_a_m'] for j in design_graph['joints'] if j['kind'] == 'revolute' and j['a'] == 'ground'}
    for b in design_graph['bodies']:
        if b['id'] in shaft_ratio and not any(o.get('crank') == b['id'] for o in outputs):
            poses[b['id']] = (pivots[b['id']][0], pivots[b['id']][1], shaft_ratio[b['id']] * theta)
    for o in outputs:
        if o.get('kind') == 'rotary_output':
            continue
        if o.get('kind') == 'rocker':
            k = o['cycles_per_motor_rev']; psi = k * theta + o['phase_rad']; r = o['radius_m']
            pc = np.array(o['crank_pivot_m']); rp = np.array(o['rocker_pivot_m'])
            pin = pc + r * np.array([math.cos(psi), math.sin(psi)])
            dvec = rp - pin; d = float(np.linalg.norm(dvec))
            if d <= 1e-9 or d >= o['coupler_m'] + o['rocker_len_m'] or d <= abs(o['coupler_m'] - o['rocker_len_m']):
                raise ValueError('No non-singular assembly in the closed form')
            u = dvec / d; x = (o['coupler_m'] ** 2 - o['rocker_len_m'] ** 2 + d * d) / (2 * d)
            h = math.sqrt(max(0., o['coupler_m'] ** 2 - x * x)); nperp = np.array([-u[1], u[0]])
            B = pin + x * u + o['branch'] * h * nperp
            poses[o['crank']] = (*(pc + r / 2 * np.array([math.cos(psi), math.sin(psi)])), psi)
            poses[o['rod']] = (*((pin + B) / 2), math.atan2(*(B - pin)[::-1]))
            poses[o['body']] = (*((rp + B) / 2), math.atan2(*(B - rp)[::-1]))
            continue
        k = o['cycles_per_motor_rev']; psi = k * theta + o['phase_rad']; r = o['radius_m']
        px, py = o['pivot_m']; u = np.array(o['axis_world']); n = np.array([-u[1], u[0]]); piv = np.array([px, py])
        pin = piv + r * np.array([math.cos(psi), math.sin(psi)])
        if o.get('kind') == 'yoke':
            poses[o['crank']] = (*((piv + pin)/2), psi)
            poses[o['body']] = (*(piv + ((pin-piv) @ u)*u), math.atan2(u[1], u[0]))
            continue
        L = o['rod_m']
        s = float((pin - piv) @ u); h = float((pin - piv) @ n); end = piv + (s + math.sqrt(L * L - h * h)) * u
        poses[o['crank']] = (px + r / 2 * math.cos(psi), py + r / 2 * math.sin(psi), psi)
        mid = (pin + end) / 2; poses[o['rod']] = (mid[0], mid[1], math.atan2(end[1] - pin[1], end[0] - pin[0]))
        poses[o['body']] = (end[0], end[1], math.atan2(u[1], u[0]))
    return poses


def _d(f, theta, h=1e-4):
    """Fourth-order central difference of a vector function of theta."""
    return (-f(theta + 2 * h) + 8 * f(theta + h) - 8 * f(theta - h) + f(theta - 2 * h)) / (12 * h)


def verify(graph, outputs, case, rows):
    """Compare each solved row with closed-form kinematics and an energy-method torque."""
    mass = {b['id']: (b['mass_kg'], b['inertia_kg_m2']) for b in graph['bodies']}; ids = [b['id'] for b in graph['bodies']]
    loads = [(l['body'], np.array(l['wrench_com'], dtype=float)) for l in case['loads']]
    g = np.array(graph['gravity_m_s2'])
    omega = case['rpm'] * 2 * math.pi / 60

    def vec(theta):
        p = _poses(graph, outputs, theta); out = []
        for b in ids:
            x, y, a = p[b]; out += [x, y, a]
        return np.array(out)

    def wrap(v):
        v = v.copy(); v[2::3] = np.unwrap(v[2::3]) if v.ndim > 1 else v[2::3]; return v

    def dq(theta):  # d(pose)/d(theta), angles differentiated continuously
        base = vec(theta)
        def f(t):
            v = vec(t); d = v - base; d[2::3] = (d[2::3] + math.pi) % (2 * math.pi) - math.pi; return base + d
        return _d(f, theta)

    def kin(theta):  # K(theta) with KE = 1/2 omega^2 K
        v = dq(theta); return sum(mass[b][0] * (v[3 * i] ** 2 + v[3 * i + 1] ** 2) + mass[b][1] * v[3 * i + 2] ** 2 for i, b in enumerate(ids))

    def pot(theta):
        p = vec(theta); return -sum(mass[b][0] * (g @ p[3 * i:3 * i + 2]) for i, b in enumerate(ids))

    pos_err = 0.; tq_err = 0.; peak = 0.; idx = {b: 3 * i for i, b in enumerate(ids)}
    for r in rows:
        th = r['theta_rad']; q = np.array(r['q']); ref = vec(th)
        d = q - ref; d[2::3] = (d[2::3] + math.pi) % (2 * math.pi) - math.pi
        pos_err = max(pos_err, float(np.max(np.abs(d))))
        v = dq(th); power = sum(load @ v[idx[b]:idx[b] + 3] for b, load in loads)
        tau = .5 * omega ** 2 * float(_d(lambda t: np.array([kin(t)]), th)[0]) + float(_d(lambda t: np.array([pot(t)]), th)[0]) - float(power)
        tq_err = max(tq_err, abs(tau - r['driver_torque_nm'])); peak = max(peak, abs(tau))
    out = {}
    for o in outputs:  # exact stroke and densely sampled peak speed (not limited to the solver samples)
        if o.get('kind') == 'rotary_output':
            ratio = o['cycles_per_motor_rev']
            out[o['id']] = {'speed_rpm': ratio * case['rpm'], 'cycles_per_motor_rev': ratio}
            continue
        if o.get('kind') == 'rocker':
            k = abs(o['cycles_per_motor_rev']); r = o['radius_m']
            pc = np.array(o['crank_pivot_m']); rp = np.array(o['rocker_pivot_m'])
            psi = np.linspace(0, 2 * math.pi, 200001) + o['phase_rad']
            pin = pc + r * np.stack([np.cos(psi), np.sin(psi)], axis=1)
            dvec = rp - pin; d = np.linalg.norm(dvec, axis=1)
            x = (o['coupler_m'] ** 2 - o['rocker_len_m'] ** 2 + d * d) / (2 * d)
            h2 = o['coupler_m'] ** 2 - x * x
            if (np.any(d <= 1e-9) or np.any(d >= o['coupler_m'] + o['rocker_len_m'])
                    or np.any(d <= abs(o['coupler_m'] - o['rocker_len_m'])) or np.any(h2 < 0)):
                raise ValueError('No non-singular closed-form assembly over the cycle')
            u = dvec / d[:, None]; nperp = np.stack([-u[:, 1], u[:, 0]], axis=1)
            B = pin + x[:, None] * u + (o['branch'] * np.sqrt(h2))[:, None] * nperp
            ang = np.unwrap(np.arctan2((B - rp)[:, 1], (B - rp)[:, 0]))
            dangle = np.gradient(ang, psi)
            omega = case['rpm'] * 2 * math.pi / 60
            out[o['id']] = {'stroke_rad': float(ang.max() - ang.min()),
                            'peak_angular_speed_rad_s': float(np.abs(dangle).max() * k * omega),
                            'cycles_per_motor_rev': k}
            continue
        k = abs(o['cycles_per_motor_rev']); r = o['radius_m']
        if o.get('kind') == 'yoke':
            out[o['id']] = dict(stroke_m=2*r, peak_speed_m_s=r*k*omega, cycles_per_motor_rev=k)
            continue
        psi = np.linspace(0, 2 * math.pi, 200001); L = o['rod_m']
        a = psi + o['phase_rad'] - math.atan2(o['axis_world'][1], o['axis_world'][0])
        dx = -r * np.sin(a) - r * r * np.sin(a) * np.cos(a) / np.sqrt(L * L - (r * np.sin(a)) ** 2)
        out[o['id']] = {'stroke_m': 2*r, 'peak_speed_m_s': float(np.abs(dx).max() * k * omega), 'cycles_per_motor_rev': k}
    return {'max_pose_error': pos_err, 'max_torque_error_nm': tq_err, 'peak_torque_nm': peak, 'outputs': out}


# ---------------------------------------------------------------------------------------------
# Bounded exhaustive search over IR designs for a multi-output requirement.

def _design(req, choice, opt):
    """Build one design: outputs sharing a stage ratio share one gear stage (branching)."""
    comps = [{'id': 'motor', 'kind': 'motor', 'params': {'position_m': [0., 0.]}}]; conns = []; stages = {}
    for o, (ratio, r, L, ax) in zip(req['outputs'], choice):
        src = ['motor', 'shaft']
        if ratio != 1:
            if ratio not in stages:
                sid = 'stage_%d' % len(stages); stages[ratio] = sid
                comps.append({'id': sid, 'kind': 'gear_stage', 'params': {'ratio': ratio, 'position_m': [0., -opt['stage_spacing_m'] * len(stages)]}})
                conns.append({'from': ['motor', 'shaft'], 'to': [sid, 'in']})
            src = [stages[ratio], 'out']
        n = o['id']
        if o.get('kind') == 'yoke':
            comps.extend([dict(id='crank_'+n, kind='crank', params=dict(radius_m=r, phase_rad=0.)),
                          dict(id=n, kind='yoke', params=dict(axis_rad=ax, slot_length_m=o['slot_length_m'],
                                                             pin_diameter_m=o['pin_diameter_m']))])
            conns.extend([{'from': src, 'to': ['crank_'+n, 'shaft']},
                          {'from': ['crank_'+n, 'pin'], 'to': [n, 'pin']}])
            continue
        comps += [{'id': 'crank_' + n, 'kind': 'crank', 'params': {'radius_m': r, 'phase_rad': 0.}},
                  {'id': 'rod_' + n, 'kind': 'rod', 'params': {'length_m': L}},
                  {'id': n, 'kind': 'slider', 'params': {'axis_rad': ax}}]
        conns += [{'from': src, 'to': ['crank_' + n, 'shaft']}, {'from': ['crank_' + n, 'pin'], 'to': ['rod_' + n, 'a']},
                  {'from': ['rod_' + n, 'b'], 'to': [n, 'pin']}]
    return {'components': comps, 'connections': conns}


def _validate_screen(spec):
    """Fail closed on unrecognised requirements and malformed grids."""
    def fields(obj, names):
        if not isinstance(obj, dict) or set(obj) != set(names.split()):
            raise ValueError('Expected exactly: ' + names)

    fields({k:v for k,v in spec.items() if k != 'prefilter_stroke'},
           'schema_version requirement material options samples_per_output_cycle max_candidates verify_tolerances')
    fields(spec['verify_tolerances'], 'pose torque_nm pin_force_n')
    fields(spec['material'], 'density_kg_m3 link_width_m link_thickness_m rotor_radius_m rotor_thickness_m '
                             'slider_width_m slider_height_m slider_thickness_m')
    for value in spec['material'].values():
        _num(value, True)
    req, opt = spec['requirement'], spec['options']
    fields(req, 'motor_rpm peak_torque_nm_max outputs')
    needs_rods = any(o.get('kind') != 'yoke' for o in req['outputs'])
    fields(opt, 'stage_ratios stage_spacing_m radius_m' + (' rod_m' if needs_rods or 'rod_m' in opt else ''))
    _num(opt['stage_spacing_m'], True)
    if type(spec['max_candidates']) is not int or spec['max_candidates'] < 1:
        raise ValueError('Expected positive candidate budget')
    if not isinstance(req['outputs'], list) or not isinstance(opt['stage_ratios'], list):
        raise ValueError('Expected lists of outputs and ratios')
    for key in (('radius_m', 'rod_m') if needs_rods else ('radius_m',)):
        if not isinstance(opt[key], list) or not opt[key]:
            raise ValueError('Empty or invalid grid')
    for o in req['outputs']:
        extra = ''
        if spec['schema_version'] == 3:
            if o.get('kind') not in ('slider', 'yoke'):
                raise ValueError('Expected slider or yoke')
            extra = ' kind slot_length_m' if o['kind'] == 'yoke' else ' kind'
        fields(o, 'id strokes_per_min stroke_m load_n axis_options_rad pin_diameter_m bearing_pressure_pa_max'+extra)
        fields(o['stroke_m'], 'min max')
        if not isinstance(o['id'], str) or not o['id']:
            raise ValueError('Expected named outputs')
        if not isinstance(o['axis_options_rad'], list) or not o['axis_options_rad']:
            raise ValueError('Missing guide orientation')
        for angle in o['axis_options_rad']:
            _num(angle)


def search(spec):
    import itertools, time
    if type(spec['schema_version']) is not int or spec['schema_version'] not in (1, 2, 3): raise ValueError('Unsupported IR search schema')
    pins = spec['schema_version'] >= 2
    prefilter = spec.get('prefilter_stroke', False)
    if type(prefilter) is not bool:
        raise ValueError('prefilter_stroke must be boolean')
    if pins:
        _validate_screen(spec)
    req = spec['requirement']; opt = spec['options']; tol = spec['verify_tolerances']; rpm = _num(req['motor_rpm'], True)
    n = spec['samples_per_output_cycle']
    if type(n) is not int or not 72 <= n <= 360: raise ValueError('samples_per_output_cycle in 72..360')
    if not 1 <= len(req['outputs']) <= 3 or len({o['id'] for o in req['outputs']}) != len(req['outputs']): raise ValueError('1 to 3 named outputs')
    for k in ('radius_m', 'rod_m'): [_num(x, True) for x in opt.get(k, [])]
    if any(type(k) is not int or k in (0, 1) or abs(k) > 4 for k in opt['stage_ratios']): raise ValueError('Stage ratios: integers, not 0 or 1, |k| <= 4')
    _num(req['peak_torque_nm_max'])
    for key in ('pose', 'torque_nm'):
        _num(tol[key], True)
    areas = {}
    if pins:
        _num(tol['pin_force_n'], True)
    per_output = []
    for o in req['outputs']:
        if spec['schema_version'] < 3 and 'kind' in o:
            raise ValueError('Typed output selection requires schema 3')
        yoke = o.get('kind') == 'yoke'
        _num(o['load_n'])
        if _num(o['stroke_m']['min']) > _num(o['stroke_m']['max']):
            raise ValueError('Invalid stroke interval')
        if pins:
            diameter = _num(o['pin_diameter_m'], True)
            if not yoke and diameter >= _num(spec['material']['link_width_m'], True):
                raise ValueError('Pin leaves no rod ligament')
            thickness = 'slider_thickness_m' if yoke else 'link_thickness_m'
            areas[o['id']] = diameter * _num(spec['material'][thickness], True)
            _num(o['bearing_pressure_pa_max'], True)
        elif {'pin_diameter_m', 'bearing_pressure_pa_max'} & o.keys():
            raise ValueError('Pin requirements need IR schema 2')
        spm = _num(o['strokes_per_min'], True)
        ratios = [k for k in [1] + list(opt['stage_ratios']) if abs(abs(k) * rpm - spm) <= 1e-9 * spm]
        rods = [None] if yoke else opt['rod_m']
        size = len(ratios) * len(opt['radius_m']) * len(rods) * len(o['axis_options_rad'])
        if size > spec['max_candidates']:
            raise ValueError('Candidate budget exceeded')
        per_output.append([(k, r, L, ax) for k in ratios for r in opt['radius_m'] for L in rods for ax in o['axis_options_rad']])
    total = math.prod(len(x) for x in per_output)
    if total > spec['max_candidates']: raise ValueError('Candidate budget exceeded: %d > %d' % (total, spec['max_candidates']))
    case = {'id': 'requirement', 'rpm': rpm, 'loads': []}
    rows = []; t0 = time.time(); solves = 0; screened = 0
    for choice in itertools.product(*per_output):
        design = _design(req, choice, opt); row = {'choice': [dict(zip(('ratio', 'radius_m', 'rod_m', 'axis_rad'), c)) for c in choice]}
        try:
            graph, outputs = compile_design(design, spec['material'])
            if prefilter:
                strokes = {out['id']: 2*out['radius_m'] for out in outputs}
                failed = [o['id'] + ':stroke' for o in req['outputs']
                          if not o['stroke_m']['min'] <= strokes[o['id']] <= o['stroke_m']['max']]
                if failed:
                    rows.append({**row, 'design': design, 'failures': failed,
                                 'exact_stroke_m': strokes, 'dynamics': 'skipped_after_stroke'})
                    screened += 1
                    continue
            loads = [{'body': o['id'], 'wrench_com': [o['load_n'] * math.cos(c[3]), o['load_n'] * math.sin(c[3]), 0.]} for o, c in zip(req['outputs'], choice)]
            cyc = max(abs(c[0]) for c in choice); c = {**case, 'loads': loads}
            if n * cyc > 3600: raise ValueError('Sample budget exceeded')
            rep = measure(graph, outputs, c, n * cyc, screen_pins=pins); solves += 1
        except (ValueError, np.linalg.LinAlgError) as exc:
            rows.append({**row, 'failures': ['compile_or_solve'], 'error': str(exc)}); continue
        failures = []
        for o in req['outputs']:
            m = rep['outputs'][o['id']]
            if pins or prefilter:
                # Centered slider, L > r. Dead centres need not land on samples.
                m['sampled_stroke_m'] = m['stroke_m']
                out = next(out for out in outputs if out['id'] == o['id'])
                m['stroke_m'] = 2 * out['radius_m']
                if out.get('kind') == 'yoke':
                    mass = next(b['mass_kg'] for b in graph['bodies'] if b['id'] == out['body'])
                    omega = rpm * out['cycles_per_motor_rev'] * math.pi / 30
                    bias = o['load_n'] + mass * float(np.dot(graph['gravity_m_s2'], out['axis_world']))
                    m['sampled_pin_force_n'] = m['peak_pin_force_n']
                    m['peak_pin_force_n'] = abs(bias) + mass * out['radius_m'] * omega**2
            if pins:
                m['bearing_pressure_pa'] = m['peak_pin_force_n'] / areas[o['id']]
                if m['bearing_pressure_pa'] > o['bearing_pressure_pa_max']:
                    failures.append(o['id'] + ':bearing_pressure')
            if m['strokes_per_min'] != o['strokes_per_min']: failures.append(o['id'] + ':frequency')
            if not o['stroke_m']['min'] <= m['stroke_m'] <= o['stroke_m']['max']: failures.append(o['id'] + ':stroke')
        if rep['peak_torque_nm'] > req['peak_torque_nm_max']: failures.append('peak_torque')
        rows.append({**row, 'design': design, 'graph': graph, 'outputs': outputs, 'case': c, 'samples': n * cyc,
                     'metrics': {k: rep[k] for k in ('peak_torque_nm', 'moving_mass_kg', 'outputs')}, 'failures': failures})
    feasible = sorted((r for r in rows if not r['failures']), key=lambda r: (r['metrics']['moving_mass_kg'], r['metrics']['peak_torque_nm']))
    search_s = time.time() - t0; t1 = time.time(); bad = []
    for r in feasible:  # every returned candidate is checked by the independent closed-form/energy method
        sim = Mechanism({**r['graph'], 'loads': r['case']['loads']}).simulate(rpm, r['samples'])
        v = verify(r['graph'], r['outputs'], r['case'], sim['rows']); fails = []
        if v['max_pose_error'] > tol['pose']: fails.append('pose')
        if v['max_torque_error_nm'] > tol['torque_nm']: fails.append('torque')
        if pins:
            bodies = {b['id']: b for b in r['graph']['bodies']}
            outputs = {o['id']: o for o in r['outputs']}
            gravity = np.array(r['graph']['gravity_m_s2'])
            if v['peak_torque_nm'] > req['peak_torque_nm_max']:
                fails.append('peak_torque')
        for o in req['outputs']:
            co = v['outputs'][o['id']]
            if pins:
                name = o['id']
                ref = np.array([_reference_force(outputs[name], bodies, gravity, rpm, o['load_n'], row['theta_rad'])
                                for row in sim['rows']])
                actual = _pin_forces(r['graph'], outputs[name], sim['rows'])
                error = float(np.linalg.norm(ref - actual, axis=1).max())
                pressure = float(np.linalg.norm(ref, axis=1).max()) / areas[name]
                if outputs[name].get('kind') == 'yoke':
                    # Independent force balance at the two dead centres.
                    out = outputs[name]
                    direction = math.atan2(out['axis_world'][1], out['axis_world'][0])
                    for angle in (direction, direction + math.pi):
                        theta = (angle - out['phase_rad']) / out['cycles_per_motor_rev']
                        force = _reference_force(out, bodies, gravity, rpm, o['load_n'], theta)
                        pressure = max(pressure, math.hypot(*force) / areas[name])
                co.update(max_pin_force_error_n=error, bearing_pressure_pa=pressure)
                if not error <= tol['pin_force_n']: fails.append(name + ':pin_force')
                if not pressure <= o['bearing_pressure_pa_max']: fails.append(name + ':reference_pressure')
            if not o['stroke_m']['min'] <= co['stroke_m'] <= o['stroke_m']['max']: fails.append(o['id'] + ':closed_form_stroke')
            if co['cycles_per_motor_rev'] * rpm != o['strokes_per_min']: fails.append(o['id'] + ':closed_form_frequency')
        r['verification'] = {**v, 'failures': fails}
        if fails: bad.append(r)
    for r in rows: r.pop('graph', None)
    winner = next((r for r in feasible if not r['verification']['failures']), None)
    status = 'verification_failed' if bad else ('candidate_found' if winner else 'no_candidate')
    return {'schema_version': spec['schema_version'], 'backend': {'numpy': np.__version__}, 'candidates': rows, 'winner': winner,
            'summary': {'status': status, 'space_size': total, 'evaluated': len(rows), 'solved': solves, 'feasible': len(feasible),
                        'stroke_prefilter_rejections': screened,
                        'verified': len(feasible) - len(bad), 'verification_failures': len(bad), 'search_wall_s': search_s,
                        'verify_wall_s': time.time() - t1, 'coverage': 'exhaustive over the declared finite space'},
            'limitations': ['Finite declared grid, enumerated exhaustively: the winner is the best in that grid, not a global optimum.',
                            'Outputs on the same stage ratio share one stage; separate stages for equal ratios are not enumerated. Crank phases fixed at 0.',
                            'Analytic mass proxies, ideal joints and gear ratios, constant speed, constant slider loads, sampled peaks only, no contact, strength certification or clearance check.']}
