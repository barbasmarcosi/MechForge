"""E031 probe 2: is FCL's CCD invariant to where the scene sits, and to argument order?

Same scene shifted in x by s (both rotation axes move together), so the relative motion is identical.
- clear: E022 designed-backlash pair at nominal centre, 12 segments of one tooth pitch (no contact).
- contact: same pair, but gear b turns 1% too slowly, so the gap closes; first contact found by
  bisection on FCL's discrete collision (tolerance 1e-9 rad) is the reference.
- spheres: 1 mm sphere on a 5 mm orbit passing a fixed 1 mm sphere (closed-form contact angle),
  with the moving body given first or second.
Run: python -I evidence/e031-fcl-ccd/probe2.py > evidence/e031-fcl-ccd/probe2.out.json
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
s_ = importlib.util.spec_from_file_location('probe', ROOT / 'evidence/e031-fcl-ccd/probe_lib.py')
P = importlib.util.module_from_spec(s_); s_.loader.exec_module(P)
import cadquery as cq  # noqa: E402

out = {'python-fcl': P.W._version('python-fcl')}
ga, gb, C, ratio, tb0, end = P.gears()
tb = lambda a: tb0 + ratio * a  # noqa: E731
slow = lambda a: tb0 + ratio * 0.99 * a  # noqa: E731


def hit_at(a, f):
    return P.dist(ga, P.T(a), gb, P.T(f(a), C)) == 0.


# reference first contact for the slowed gear, by bisection over [0, 6 pitches]
lo, hi = 0., 6 * end
if not hit_at(hi, slow):
    raise SystemExit('slowed pair does not reach contact in 6 pitches')
while hi - lo > 1e-9:
    mid = (lo + hi) / 2
    if hit_at(mid, slow): hi = mid
    else: lo = mid
contact = hi
out['contact_reference'] = {'first_contact_theta_a_rad': contact, 'bisection_tol_rad': 1e-9,
                            'distance_just_before_mm': P.dist(ga, P.T(lo), gb, P.T(slow(lo), C))}
rows = []
for shift in (-C, -C / 2, 0., 10., 100.):
    r = {'shift_x_mm': shift}
    false = 0
    for k in range(12):
        a0, a1 = end * k / 12, end * (k + 1) / 12
        h, _ = P.ccd(ga, P.T(a0, shift), P.T(a1, shift), gb, P.T(tb(a0), C + shift), P.T(tb(a1), C + shift))
        false += h
    r['clear_segments_reported_colliding'] = false
    a0, a1 = contact - end / 12, contact + end / 12  # segment that contains the true first contact
    h, toc = P.ccd(ga, P.T(a0, shift), P.T(a1, shift), gb, P.T(slow(a0), C + shift), P.T(slow(a1), C + shift))
    r['contact_segment'] = {'collide': h, 'theta_a_at_toc_rad': a0 + toc * (a1 - a0) if h else None,
                            'error_rad': (a0 + toc * (a1 - a0) - contact) if h else None}
    rows.append(r)
out['gear_shift'] = rows

sph, _ = P.mesh(cq.Workplane().sphere(1.).translate((5., 0., 0.)).val().wrapped)
fixed, _ = P.mesh(cq.Workplane().sphere(1.).val().wrapped)
exact = math.pi / 3 - 2 * math.asin(0.2)
srows = []
for X in (0., 10.):
    fx, fy = X + 2.5, 5 * math.sin(math.pi / 3)
    for order in ('moving_first', 'moving_second'):
        for motion in ('CCDM_SCREW', 'CCDM_LINEAR'):
            if order == 'moving_first':
                h, toc = P.ccd(sph, P.T(0., X), P.T(math.pi / 2, X), fixed, P.T(0., fx, fy), P.T(0., fx, fy), motion)
            else:
                h, toc = P.ccd(fixed, P.T(0., fx, fy), P.T(0., fx, fy), sph, P.T(0., X), P.T(math.pi / 2, X), motion)
            srows.append({'axis_x_mm': X, 'order': order, 'motion': motion, 'collide': h,
                          'contact_angle_rad': toc * math.pi / 2 if h else None, 'exact_rad': exact})
out['spheres'] = srows
json.dump(out, sys.stdout, indent=1)
