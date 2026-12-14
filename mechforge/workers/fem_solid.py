"""Standalone Gmsh + CalculiX worker (structural profile): STEP -> C3D10 mesh -> linear static solve.

Request (JSON on stdin):
  step_file, step_scale_to_m (1e-3 for a millimetre STEP), mesh_size_m, work_dir,
  material {young_pa, poisson},
  constraints: [{region, dofs}], region = {"plane": "x"|"y"|"z", "value_m": v} selects the boundary
      surfaces lying in that plane, or {"point_m": [x, y, z]} selects the nearest mesh node,
  tractions: [{region, kind, ...}] with kind
      "uniform_force" (force_n: total [Fx, Fy, Fz] spread uniformly over the region area),
      "torque_x" (torque_nm about +X through the area centroid, shear traction linear in radius),
  bands: [{"id", "x_m", "half_width_m"}] -> all nodes with |x - x_m| <= half_width_m are returned
      with coordinates, displacement and nodal stress (CalculiX extrapolated, averaged).
Loads are consistent nodal forces on the quadratic surface triangles (6-point Gauss rule on the
isoparametric map), so the applied resultant force and moment are reported back for checking.
Optional split_x_m: [a, ...] cuts the solid at planes x = a before meshing (conformal), so that a
region {"plane": "x", "value_m": a} selects the internal cut face, e.g. to load a shaft section.
Optional body_force_density: {origin_n_m3, gradient_n_m4}, an affine force per unit volume
in the mesh frame. This uses straight-sided tetrahedra and consistent quadratic nodal forces.
Everything inside is SI after the STEP scaling. Input, mesh, .inp, .dat, .frd and .sta files stay
in work_dir as raw evidence.
"""
import json
import math
import os
import subprocess
import sys
import time

DUNAVANT = [(0.445948490915965, 0.445948490915965, 0.223381589678011),
            (0.108103018168070, 0.445948490915965, 0.223381589678011),
            (0.445948490915965, 0.108103018168070, 0.223381589678011),
            (0.091576213509771, 0.091576213509771, 0.109951743655322),
            (0.816847572980459, 0.091576213509771, 0.109951743655322),
            (0.091576213509771, 0.816847572980459, 0.109951743655322)]
GMSH_TET10_TO_ABAQUS = [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]
TET_EDGES = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]


def tri6_shape(x, y):
    l1, l2, l3 = 1 - x - y, x, y
    n = [l1 * (2 * l1 - 1), l2 * (2 * l2 - 1), l3 * (2 * l3 - 1), 4 * l1 * l2, 4 * l2 * l3, 4 * l3 * l1]
    dx = [-(4 * l1 - 1), 4 * l2 - 1, 0., 4 * (l1 - l2), 4 * l3, -4 * l3]
    dy = [-(4 * l1 - 1), 0., 4 * l3 - 1, -4 * l2, 4 * l2, 4 * (l1 - l3)]
    return n, dx, dy


def quad_points(tris, coords):
    """Yield (node_tags, N, point, dA) over all quadrature points of the 6-node triangles."""
    for tags in tris:
        P = [coords[t] for t in tags]
        for x, y, w in DUNAVANT:
            n, dx, dy = tri6_shape(x, y)
            pt = [sum(n[i] * P[i][k] for i in range(6)) for k in range(3)]
            a = [sum(dx[i] * P[i][k] for i in range(6)) for k in range(3)]
            b = [sum(dy[i] * P[i][k] for i in range(6)) for k in range(3)]
            c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
            yield tags, n, pt, .5 * w * math.sqrt(c[0] ** 2 + c[1] ** 2 + c[2] ** 2)


def add_affine_body_load(tets, coords, field, loads, tol):
    """Integrate the quadratic shape functions times a linear field on straight C3D10s."""
    import numpy as np

    directions = np.asarray(field['gradient_n_m4'], dtype=float)
    origin = np.asarray(field['origin_n_m3'], dtype=float)
    if directions.shape != (3, 3) or origin.shape != (3,) or not all(
            np.isfinite(value).all() for value in (directions, origin)):
        raise ValueError('Expected a finite affine body force density')
    tags = np.asarray([nodes for _, nodes in tets], dtype=int)
    points = np.array([[coords[node] for node in row] for row in tags])
    corners = points[:, :4, :]
    for index, (a, b) in enumerate(TET_EDGES, 4):
        if np.max(np.abs(points[:, index, :] - (corners[:, a, :] + corners[:, b, :]) / 2)) > tol:
            raise ValueError('Affine body loads require straight-sided tetrahedra')
    volumes = np.abs(np.linalg.det(corners[:, 1:, :] - corners[:, :1, :])) / 6
    if np.any(volumes <= 0):
        raise ValueError('Degenerate tetrahedron in body load integration')
    # The five-point tetrahedral rule integrates cubics exactly. Weights are per unit volume.
    barycentric = np.full((5, 4), 1 / 6)
    barycentric[0, :] = 1 / 4
    barycentric[range(1, 5), range(4)] = 1 / 2
    weights = np.array([-4 / 5, *([9 / 20] * 4)])
    shape = np.column_stack([barycentric * (2 * barycentric - 1),
                             *[4 * barycentric[:, a] * barycentric[:, b] for a, b in TET_EDGES]])
    integrals = shape.T @ (weights[:, None] * barycentric)
    nodal = volumes[:, None, None] * (integrals @ (corners @ directions.T + origin))
    merged = np.zeros((max(coords) + 1, 3))
    np.add.at(merged, tags.ravel(), nodal.reshape(-1, 3))
    for node in np.unique(tags):
        loads[int(node)] = merged[node].tolist()
    return float(np.sum(volumes))


def read_frd(path):
    blocks, current, name = {}, None, None
    with open(path) as fh:
        for line in fh:
            if line.startswith(' -4'):
                name = line.split()[1]; current = blocks.setdefault(name, {})
            elif line.startswith(' -1') and current is not None:
                node = int(line[3:13]); vals = []
                rest = line[13:].rstrip('\n')
                for i in range(0, len(rest), 12):
                    field = rest[i:i + 12].strip()
                    if field:
                        vals.append(float(field))
                current[node] = vals
            elif line.startswith(' -3'):
                current = None
    return blocks


def main():
    spec = json.load(sys.stdin)
    t0 = time.time()
    import gmsh
    wd = spec['work_dir']; os.makedirs(wd, exist_ok=True)
    gmsh.initialize(['gmsh', '-nt', '1'])
    gmsh.option.setNumber('General.Terminal', 0)
    gmsh.option.setNumber('Geometry.OCCScaling', spec['step_scale_to_m'])
    gmsh.model.add('part')
    gmsh.model.occ.importShapes(spec['step_file'])
    gmsh.model.occ.synchronize()
    vols = gmsh.model.getEntities(3)
    if len(vols) != 1:
        raise RuntimeError('expected exactly one volume, got %d' % len(vols))
    splits = spec.get('split_x_m', [])
    if splits:
        # cut the solid with planes x = a so that each cut becomes an internal face that a load can act on;
        # fragment keeps the mesh conformal across the cut, and leftover pieces of the cutting disks are removed
        bb = gmsh.model.getBoundingBox(*vols[0]); r = 2 * max(bb[4] - bb[1], bb[5] - bb[2]) + 1e-3
        disks = [(2, gmsh.model.occ.addDisk(a, 0., 0., r, r, zAxis=[1., 0., 0.], xAxis=[0., 1., 0.])) for a in splits]
        gmsh.model.occ.fragment(vols, disks)
        gmsh.model.occ.synchronize()
        vols = gmsh.model.getEntities(3)
        bounding = {abs(t) for _, t in gmsh.model.getBoundary(vols, oriented=False, combined=False)}
        loose = [(2, t) for _, t in gmsh.model.getEntities(2) if t not in bounding]
        gmsh.model.occ.remove(loose, recursive=True)
        gmsh.model.occ.synchronize()
        vols = gmsh.model.getEntities(3)
        if len(vols) != len(splits) + 1:
            raise RuntimeError('split produced %d volumes, expected %d' % (len(vols), len(splits) + 1))
    h = spec['mesh_size_m']
    gmsh.option.setNumber('Mesh.MeshSizeMin', h)
    gmsh.option.setNumber('Mesh.MeshSizeMax', h)
    gmsh.option.setNumber('Mesh.MeshSizeFromCurvature', 0)
    gmsh.option.setNumber('Mesh.ElementOrder', 2)
    gmsh.option.setNumber('Mesh.Algorithm3D', 1)
    gmsh.model.mesh.generate(3)
    gmsh.write(os.path.join(wd, 'mesh.msh'))
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    coords = {int(t): (xyz[3 * i], xyz[3 * i + 1], xyz[3 * i + 2]) for i, t in enumerate(tags)}
    tets = []
    for _, vtag in vols:
        etypes, etags, enodes = gmsh.model.mesh.getElements(3, vtag)
        for et, el, nd in zip(etypes, etags, enodes):
            if et != 11:
                raise RuntimeError('unexpected volume element type %d' % et)
            for i, e in enumerate(el):
                tets.append((int(e), [int(nd[10 * i + j]) for j in GMSH_TET10_TO_ABAQUS]))
    bmin = min(c[0] for c in coords.values()), min(c[1] for c in coords.values()), min(c[2] for c in coords.values())
    bmax = max(c[0] for c in coords.values()), max(c[1] for c in coords.values()), max(c[2] for c in coords.values())
    surfaces = []
    seen = set()
    for dim, tag in gmsh.model.getBoundary(vols, oriented=False, combined=False):
        if abs(tag) in seen:  # an internal cut face bounds two volumes; count it once
            continue
        seen.add(abs(tag))
        bb = gmsh.model.getBoundingBox(2, abs(tag))
        surf_types, _, s_nodes = gmsh.model.mesh.getElements(2, abs(tag))
        tris = []
        for st, nd in zip(surf_types, s_nodes):
            if st != 9:
                raise RuntimeError('unexpected surface element type %d' % st)
            tris += [[int(nd[6 * i + j]) for j in range(6)] for i in range(len(nd) // 6)]
        # plane membership is judged on the mesh nodes, not the OCC box, which a fragment pads by the shape tolerance
        pts = [coords[n] for t in tris for n in t]
        bb = tuple(min(p[k] for p in pts) for k in range(3)) + tuple(max(p[k] for p in pts) for k in range(3))
        surfaces.append({'tag': abs(tag), 'bbox': bb, 'tris': tris})
    gmsh.finalize()
    tol = 1e-9 + 1e-6 * max(b - a for a, b in zip(bmin, bmax))

    def region_tris(region):
        k = 'xyz'.index(region['plane']); v = region['value_m']; out = []
        for s in surfaces:
            if abs(s['bbox'][k] - v) <= tol and abs(s['bbox'][k + 3] - v) <= tol:
                out += s['tris']
        if not out:
            raise RuntimeError('no boundary surface in plane %s=%g' % (region['plane'], v))
        return out

    boundary = []
    for c in spec['constraints']:
        r = c['region']
        if 'point_m' in r:
            p = r['point_m']; node = min(coords, key=lambda n: sum((coords[n][k] - p[k]) ** 2 for k in range(3)))
            if 'max_distance_m' in r and math.dist(coords[node], p) > r['max_distance_m']:
                raise ValueError('Constraint point has no coincident mesh node')
            nodes = [node]
        else:
            nodes = sorted({n for t in region_tris(r) for n in t})
        boundary.append({'region': r, 'dofs': c['dofs'], 'nodes': nodes})

    loads = {}
    applied = []
    if 'body_force_density' in spec:
        volume = add_affine_body_load(tets, coords, spec['body_force_density'], loads, tol)
        applied.append({'kind': 'affine_body_force', 'volume_m3': volume})
    for tr in spec['tractions']:
        tris = region_tris(tr['region'])
        area = 0.; cy = cz = 0.
        for _, _, p, dA in quad_points(tris, coords):
            area += dA; cy += p[1] * dA; cz += p[2] * dA
        cy /= area; cz /= area
        jp = sum(((p[1] - cy) ** 2 + (p[2] - cz) ** 2) * dA for _, _, p, dA in quad_points(tris, coords))
        for ntags, n, p, dA in quad_points(tris, coords):
            if tr['kind'] == 'uniform_force':
                t = [f / area for f in tr['force_n']]
            elif tr['kind'] == 'torque_x':
                s = tr['torque_nm'] / jp; t = [0., -s * (p[2] - cz), s * (p[1] - cy)]
            else:
                raise ValueError('unknown traction kind')
            for i, node in enumerate(ntags):
                f = loads.setdefault(node, [0., 0., 0.])
                for k in range(3):
                    f[k] += n[i] * t[k] * dA
        applied.append({'region': tr['region'], 'kind': tr['kind'], 'area_m2': area, 'centroid_yz_m': [cy, cz],
                        'polar_moment_m4': jp})
    resultant = [sum(f[k] for f in loads.values()) for k in range(3)]
    moment = [0., 0., 0.]
    for node, f in loads.items():
        x, y, z = coords[node]
        moment[0] += y * f[2] - z * f[1]; moment[1] += z * f[0] - x * f[2]; moment[2] += x * f[1] - y * f[0]

    inp = os.path.join(wd, 'job.inp')
    E, nu = spec['material']['young_pa'], spec['material']['poisson']
    with open(inp, 'w') as fh:
        fh.write('*HEADING\nMechForge fem_solid\n*NODE, NSET=NALL\n')
        for n in sorted(coords):
            fh.write('%d, %.13e, %.13e, %.13e\n' % ((n,) + coords[n]))  # CalculiX: <= 20 characters per field
        fh.write('*ELEMENT, TYPE=C3D10, ELSET=EALL\n')
        for e, nd in tets:
            fh.write('%d, %s\n' % (e, ', '.join(str(x) for x in nd)))
        fh.write('*MATERIAL, NAME=MAT\n*ELASTIC\n%.13e, %.13e\n*SOLID SECTION, ELSET=EALL, MATERIAL=MAT\n' % (E, nu))
        for i, b in enumerate(boundary):
            fh.write('*NSET, NSET=BC%d\n' % i)
            for j in range(0, len(b['nodes']), 12):
                fh.write(', '.join(str(x) for x in b['nodes'][j:j + 12]) + '\n')
        fh.write('*NSET, NSET=BCALL\n')
        allbc = sorted({n for b in boundary for n in b['nodes']})
        for j in range(0, len(allbc), 12):
            fh.write(', '.join(str(x) for x in allbc[j:j + 12]) + '\n')
        fh.write('*STEP\n*STATIC\n*BOUNDARY\n')
        for i, b in enumerate(boundary):
            for d in b['dofs']:
                fh.write('BC%d, %d, %d, 0.\n' % (i, d, d))
        fh.write('*CLOAD\n')
        for node in sorted(loads):
            for k in range(3):
                if loads[node][k] != 0.:
                    fh.write('%d, %d, %.13e\n' % (node, k + 1, loads[node][k]))
        fh.write('*NODE FILE\nU, RF\n*EL FILE\nS\n*NODE PRINT, NSET=BCALL, TOTALS=ONLY\nRF\n*END STEP\n')
    started = time.time()
    proc = subprocess.run(['ccx', '-i', 'job'], cwd=wd, capture_output=True, text=True, timeout=spec.get('ccx_timeout_s', 1200))
    with open(os.path.join(wd, 'ccx_stdout.txt'), 'w') as fh:
        fh.write(proc.stdout); fh.write(proc.stderr)
    ccx_time = time.time() - started
    if proc.returncode != 0 or 'Job finished' not in proc.stdout:
        print(json.dumps({'status': 'ccx_failed', 'returncode': proc.returncode, 'stdout_tail': proc.stdout[-3000:]}))
        return
    frd = read_frd(os.path.join(wd, 'job.frd'))
    U, S, RF = frd['DISP'], frd['STRESS'], frd.get('FORC', {})
    reaction = None
    with open(os.path.join(wd, 'job.dat')) as fh:
        lines = fh.read().splitlines()
    for i, line in enumerate(lines):
        if 'total force' in line and 'BCALL' in line.upper():
            reaction = [float(v) for v in lines[i + 2].split()[:3]] if not lines[i + 1].split() else [float(v) for v in lines[i + 1].split()[:3]]
    constrained = {(n, d - 1) for b in boundary for n in b['nodes'] for d in b['dofs']}
    on_constrained = [sum(f[k] for n, f in loads.items() if (n, k) in constrained) for k in range(3)]
    gauge_reaction = None
    if 'body_force_density' in spec:
        gauge_reaction = max(abs(RF[n][d] - loads.get(n, (0., 0., 0.))[d]) for n, d in constrained)
    bands = []
    for band in spec.get('bands', []):
        rows = [{'node': n, 'x': coords[n], 'u': U[n][:3], 's': S[n][:6]} for n in coords
                if abs(coords[n][0] - band['x_m']) <= band['half_width_m']]
        bands.append({'id': band['id'], 'x_m': band['x_m'], 'half_width_m': band['half_width_m'], 'nodes': rows})
    regions = []
    for rq in spec.get('report_regions', []):
        nodes = sorted({n for t in region_tris(rq['region']) for n in t})
        regions.append({'id': rq['id'], 'nodes': [{'node': n, 'x': coords[n], 'u': U[n][:3]} for n in nodes]})
    import gmsh as _g
    from importlib import metadata
    print(json.dumps({'status': 'solved', 'mesh': {'nodes': len(coords), 'tets': len(tets), 'mesh_size_m': h,
                                                   'bbox_m': [bmin, bmax]},
                      'applied_loads': applied, 'load_resultant_n': resultant, 'load_moment_origin_nm': moment,
                      'constraint_reaction_n': reaction, 'load_on_constrained_dofs_n': on_constrained, 'max_abs_displacement_m': max(max(abs(v) for v in u[:3]) for u in U.values()),
                      'max_constraint_reaction_component_n': gauge_reaction,
                      'bands': bands, 'regions': regions,
                      'files': sorted(os.listdir(wd)),
                      'backend': {'gmsh': _g.__version__, 'ccx': proc.stdout.split('Version')[1].split()[0].rstrip(',') if 'Version' in proc.stdout else None,
                                  'python': sys.version.split()[0]},
                      'ccx_wall_time_s': ccx_time, 'wall_time_s': time.time() - t0}))


if __name__ == '__main__':
    main()
