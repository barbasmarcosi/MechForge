"""E031 probe helpers (meshes, transforms, distance, CCD call).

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




def gears():
    inp = ROOT / 'evidence/e022-fcl/run/inputs/e015_pair_designed_backlash'
    greq = json.loads((inp / 'request.json').read_text())['spec']; gres = json.loads((inp / 'result.json').read_text())
    z1, z2 = greq['teeth']
    ga, _ = mesh(cq.importers.importStep(str(inp / gres['gears'][0]['step']['file'])).val().wrapped)
    gb, _ = mesh(cq.importers.importStep(str(inp / gres['gears'][1]['step']['file'])).val().wrapped)
    return ga, gb, gres['mesh']['nominal_center_distance_m'] * 1e3, -z1 / z2, gres['mesh']['driven_phase_rad'], 2 * math.pi / z1
