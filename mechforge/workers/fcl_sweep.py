"""Worker: rotating-pair clearance with python-fcl on tessellated STEP solids (cad profile).

Request (stdin JSON, lengths in metres, angles in radians):
  bodies: [{id, step_file (mm STEP)} | {id, sphere: {radius_m, center_m}, step_dir}]
  tessellation: {linear_m, angular_rad}
  pairs: [{id, a, b, center_distance_m,
           ratio,                 # theta_b = theta_b0 + ratio * (theta_a - theta_a0)
           theta_a0_rad, theta_b0_rad, theta_a1_rad,
           poses: [[theta_a, theta_b], ...],   # optional fixed poses to report distances at
           floor_m,               # certified sweep stops once mesh clearance minus tessellation is below this
           ccd_steps}]            # FCL continuousCollide (screw motion, conservative advancement) segments
Body a rotates about the world Z axis; body b sits at (center_distance, 0, 0) and rotates about its
own Z axis. Each body's STEP frame is its rotation frame.

Certified sweep: if the mesh distance at theta_a is d and both meshes are within delta_a, delta_b of
the true surfaces, the true distance over the next step h is at least d - delta_a - delta_b - V*h,
with V = Ra + Rb*|ratio| (largest vertex radius plus deflection), because the distance between two
point sets is 1-Lipschitz in their displacements and no point moves farther than its arc.
The step is h = 0.9 * (d - delta_a - delta_b) / V. The lower bound reported per interval uses both
ends: (d_k + d_k+1 - V*h)/2 - delta_a - delta_b.
"""
import hashlib
import json
import math
import sys
import time

import numpy as np


def _version(name):
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:  # noqa: BLE001
        return None


def tessellate(shape, lin_mm, ang):
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    BRepTools.Clean_s(shape)
    BRepMesh_IncrementalMesh(shape, lin_mm, False, ang, False)
    V, F, dmax = [], [], 0.0
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face_s(ex.Current()); loc = TopLoc_Location(); tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            raise RuntimeError('face without triangulation')
        tr = loc.Transformation(); o = len(V); dmax = max(dmax, tri.Deflection())
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(tr); V.append((p.X(), p.Y(), p.Z()))
        rev = f.Orientation() == TopAbs_REVERSED
        for i in range(1, tri.NbTriangles() + 1):
            a, b, c = tri.Triangle(i).Get()
            F.append((o + a - 1, o + c - 1, o + b - 1) if rev else (o + a - 1, o + b - 1, o + c - 1))
        ex.Next()
    return np.array(V, float), np.array(F, np.int64), dmax


def main():
    spec = json.load(sys.stdin)
    t0 = time.time()
    import cadquery as cq
    import fcl
    MM = 1e-3
    tess = spec['tessellation']; lin_mm = tess['linear_m'] / MM
    bodies, info = {}, {}
    for b in spec['bodies']:
        if 'sphere' in b:
            s = b['sphere']; c = [x / MM for x in s['center_m']]
            solid = cq.Workplane().sphere(s['radius_m'] / MM).translate(tuple(c)).val()
            path = b['step_dir'].rstrip('/') + '/' + b['id'] + '.step'
            cq.exporters.export(cq.Workplane().add(solid), path)
            step_file = path
        else:
            step_file = b['step_file']
        shape = cq.importers.importStep(step_file).val().wrapped
        V, F, dmax = tessellate(shape, lin_mm, tess['angular_rad'])
        model = fcl.BVHModel(); model.beginModel(len(V), len(F)); model.addSubModel(V, F); model.endModel()
        rmax = float(np.max(np.hypot(V[:, 0], V[:, 1])))
        bodies[b['id']] = model
        info[b['id']] = {'step_sha256': hashlib.sha256(open(step_file, 'rb').read()).hexdigest(),
                         'vertices': int(len(V)), 'triangles': int(len(F)), 'deflection_m': dmax * MM,
                         'max_vertex_radius_m': rmax * MM}

    def T(th, x):
        c, s = math.cos(th), math.sin(th)
        return fcl.Transform(np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]]), np.array([x, 0., 0.]))

    def dist(pair, ta, tb):
        oa = fcl.CollisionObject(bodies[pair['a']], T(ta, 0.)); ob = fcl.CollisionObject(bodies[pair['b']], T(tb, pair['center_distance_m'] / MM))
        cr = fcl.CollisionResult(); hit = fcl.collide(oa, ob, fcl.CollisionRequest(), cr) > 0
        if hit:
            return 0.0, True
        return fcl.distance(oa, ob, fcl.DistanceRequest(), fcl.DistanceResult()) * MM, False

    out_pairs = []
    for p in spec['pairs']:
        da, db = info[p['a']]['deflection_m'], info[p['b']]['deflection_m']; dsum = da + db
        V = (info[p['a']]['max_vertex_radius_m'] + da) + (info[p['b']]['max_vertex_radius_m'] + db) * abs(p['ratio'])
        tb_of = lambda ta: p['theta_b0_rad'] + p['ratio'] * (ta - p['theta_a0_rad'])  # noqa: E731
        poses = []
        for ta, tb in p.get('poses', []):
            d, hit = dist(p, ta, tb); poses.append({'theta_a_rad': ta, 'theta_b_rad': tb, 'mesh_distance_m': d, 'mesh_collide': hit})
        # certified sweep
        ta, end = p['theta_a0_rad'], p['theta_a1_rad']; rows = []; status = 'clear'; lb = math.inf
        t_s = time.time()
        while True:
            d, hit = dist(p, ta, tb_of(ta)); rows.append([ta, d])
            if hit or d - dsum <= p['floor_m']:
                status = 'contact' if hit else 'below_floor'; break
            if ta >= end:
                break
            h = min(0.9 * (d - dsum) / V, end - ta); ta = min(ta + h, end)
            if len(rows) > 200000:
                status = 'step_limit'; break
        for (t1, d1), (t2, d2) in zip(rows, rows[1:]):
            lb = min(lb, (d1 + d2 - V * (t2 - t1)) / 2 - dsum)
        sweep = {'status': status, 'steps': len(rows), 'speed_bound_m_per_rad': V, 'tessellation_sum_m': dsum,
                 'certified_lower_bound_m': lb if status == 'clear' else None,
                 'min_mesh_distance_m': min(r[1] for r in rows), 'theta_a_at_min_rad': min(rows, key=lambda r: r[1])[0],
                 'stopped_at_theta_a_rad': rows[-1][0], 'last_clear_theta_a_rad': rows[-2][0] if status != 'clear' and len(rows) > 1 else None,
                 'wall_time_s': time.time() - t_s, 'samples': rows}
        # FCL's own continuous collision over the same motion, split in segments
        ccd = []
        n = p.get('ccd_steps', 0)
        for k in range(n):
            a0 = p['theta_a0_rad'] + (end - p['theta_a0_rad']) * k / n; a1 = p['theta_a0_rad'] + (end - p['theta_a0_rad']) * (k + 1) / n
            oa = fcl.CollisionObject(bodies[p['a']], T(a0, 0.)); ob = fcl.CollisionObject(bodies[p['b']], T(tb_of(a0), p['center_distance_m'] / MM))
            req = fcl.ContinuousCollisionRequest(num_max_iterations=100, toc_err=1e-6, ccd_motion_type=fcl.CCDMotionType.CCDM_SCREW,
                                                 ccd_solver_type=fcl.CCDSolverType.CCDC_CONSERVATIVE_ADVANCEMENT)
            res = fcl.ContinuousCollisionResult()
            fcl.continuousCollide(oa, T(a1, 0.), ob, T(tb_of(a1), p['center_distance_m'] / MM), req, res)
            ccd.append({'theta_a_from_rad': a0, 'theta_a_to_rad': a1, 'collide': bool(res.is_collide),
                        'theta_a_contact_rad': a0 + res.time_of_contact * (a1 - a0) if res.is_collide else None})
        out_pairs.append({'id': p['id'], 'poses': poses, 'sweep': sweep, 'fcl_ccd': ccd})
    print(json.dumps({'bodies': info, 'pairs': out_pairs, 'wall_time_s': time.time() - t0,
                      'backend': {'python-fcl': _version('python-fcl'), 'cadquery': _version('cadquery'),
                                  'cadquery-ocp': _version('cadquery-ocp'), 'numpy': np.__version__, 'python': sys.version.split()[0]}}))


if __name__ == '__main__':
    main()
