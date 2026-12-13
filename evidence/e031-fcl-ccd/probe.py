"""E031 probe: why does FCL continuous collision report contact on gear pairs that are clear?

Run with the cad profile:  python evidence/e031-fcl-ccd/probe.py > evidence/e031-fcl-ccd/probe.out.json
Uses the E022 input copies (designed backlash pair, nominal centre) and the E022 worker's tessellation.
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import fcl
import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
spec_ = importlib.util.spec_from_file_location('fcl_sweep', ROOT / 'mechforge/workers/fcl_sweep.py')
W = importlib.util.module_from_spec(spec_); spec_.loader.exec_module(W)
LIN_MM, ANG = 5e-4, 0.05


def mesh(shape):
    V, F, d = W.tessellate(shape, LIN_MM, ANG)
    m = fcl.BVHModel(); m.beginModel(len(V), len(F)); m.addSubModel(V, F); m.endModel()
    return m, d


def T(th, x=0., y=0.):
    c, s = math.cos(th), math.sin(th)
    return fcl.Transform(np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]]), np.array([x, y, 0.]))


def dist(ma, ta, mb, tb):
    oa, ob = fcl.CollisionObject(ma, ta), fcl.CollisionObject(mb, tb)
    if fcl.collide(oa, ob, fcl.CollisionRequest(), fcl.CollisionResult()):
        return 0.
    return fcl.distance(oa, ob, fcl.DistanceRequest(), fcl.DistanceResult())


def ccd(ma, ta0, ta1, mb, tb0, tb1, motion='CCDM_SCREW', iters=100, toc_err=1e-6):
    req = fcl.ContinuousCollisionRequest(num_max_iterations=iters, toc_err=toc_err, ccd_motion_type=getattr(fcl.CCDMotionType, motion),
                                         ccd_solver_type=fcl.CCDSolverType.CCDC_CONSERVATIVE_ADVANCEMENT)
    res = fcl.ContinuousCollisionResult()
    fcl.continuousCollide(fcl.CollisionObject(ma, ta0), ta1, fcl.CollisionObject(mb, tb0), tb1, req, res)
    return bool(res.is_collide), float(res.time_of_contact)


out = {'python-fcl': W._version('python-fcl')}

# 1. Offset-axis test with spheres (closed form). Body b is a sphere of radius 1 mm whose centre sits
# 5 mm from b's rotation axis; b's axis is at (X, 0). Body a is a fixed sphere of radius 1 mm.
# Only the location of b's axis changes between the variants, so the relative motion is identical.
sph, dsph = mesh(cq.Workplane().sphere(1.).translate((5., 0., 0.)).val().wrapped)
fixed, _ = mesh(cq.Workplane().sphere(1.).val().wrapped)
rows = []
for X in (0., 10., 50.):
    # fixed sphere at angle 60 deg on b's orbit circle: contact when centres are 2 mm apart
    fx, fy = X + 5 * math.cos(math.pi / 3), 5 * math.sin(math.pi / 3)
    exact = math.pi / 3 - 2 * math.asin(2 / (2 * 5))  # angle where chord = 2 mm
    t_end = math.pi / 2
    for motion in ('CCDM_SCREW', 'CCDM_LINEAR'):
        # a: fixed sphere (zero motion); b: rotating
        hit, toc = ccd(fixed, T(0., fx, fy), T(0., fx, fy), sph, T(0., X), T(t_end, X), motion)
        rows.append({'axis_x_mm': X, 'motion': motion, 'collide': hit, 'contact_angle_rad': toc * t_end if hit else None,
                     'exact_contact_angle_rad': exact})
out['offset_axis_spheres'] = rows

# 2. Gear pair from E022 (designed backlash, nominal centre): one tooth pitch in 12 segments.
inp = ROOT / 'evidence/e022-fcl/run/inputs/e015_pair_designed_backlash'
greq = json.loads((inp / 'request.json').read_text())['spec']; gres = json.loads((inp / 'result.json').read_text())
z1, z2 = greq['teeth']
ga, da = mesh(cq.importers.importStep(str(inp / gres['gears'][0]['step']['file'])).val().wrapped)
gb, db = mesh(cq.importers.importStep(str(inp / gres['gears'][1]['step']['file'])).val().wrapped)
C = gres['mesh']['nominal_center_distance_m'] * 1e3; ratio = -z1 / z2; tb0 = gres['mesh']['driven_phase_rad']
end = 2 * math.pi / z1; n = 12
tb = lambda a: tb0 + ratio * a  # noqa: E731
seg = []
for k in range(n):
    a0, a1 = end * k / n, end * (k + 1) / n
    r = {'theta_a_from_rad': a0, 'theta_a_to_rad': a1,
         'mesh_distance_start_mm': dist(ga, T(a0), gb, T(tb(a0), C)), 'mesh_distance_end_mm': dist(ga, T(a1), gb, T(tb(a1), C))}
    for motion in ('CCDM_SCREW', 'CCDM_LINEAR'):
        for iters in (100, 10000):
            hit, toc = ccd(ga, T(a0), T(a1), gb, T(tb(a0), C), T(tb(a1), C), motion, iters)
            key = '%s_%d' % (motion, iters)
            r[key] = {'collide': hit, 'toc': toc}
            if hit:  # true distance at the pose FCL reports as first contact
                at = a0 + toc * (a1 - a0)
                r[key]['mesh_distance_at_toc_mm'] = dist(ga, T(at), gb, T(tb(at), C))
    # 3. Same motion with gear b's axis at the origin and gear a's axis at (-C, 0): identical relative motion.
    hit, toc = ccd(ga, T(a0, -C), T(a1, -C), gb, T(tb(a0)), T(tb(a1)), 'CCDM_SCREW', 100)
    r['CCDM_SCREW_b_axis_at_origin'] = {'collide': hit, 'toc': toc}
    seg.append(r)
out['gear_designed_backlash_nominal'] = {'center_distance_mm': C, 'deflection_mm': [da, db], 'segments': seg}
json.dump(out, sys.stdout, indent=1)
