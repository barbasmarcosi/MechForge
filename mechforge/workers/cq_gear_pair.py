"""Standalone CQ Gears worker (cad profile): JSON request on stdin, JSON result on stdout.

Builds an external spur pair with cq_gears (involute flanks), then measures the solids with
OpenCASCADE directly instead of trusting the generator's own attributes:
- tip, root and pitch-circle tooth thickness from planar sections of the solid;
- involute flank half-thickness at several radii vs the textbook relation
  s(r) = r * (s0/d0 + inv(a0) - inv(a(r)));
- volume, mass, polar inertia (OCC GProp), STEP export and re-import volume;
- meshing sweep over one driven pitch: common (interference) volume and minimum distance.
Lengths inside this worker are millimetres (CAD convention); every SI output is converted
explicitly at the boundary and named with its unit.
"""
import json
import math
import sys
import time

MM = 1e-3


def _version(name):
    from importlib import metadata
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _section_arcs(cq, solid, radius, z_mid):
    """Angular extents (rad) of material along the circle of `radius` in the plane z=z_mid."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    edge = cq.Edge.makeCircle(radius, cq.Vector(0, 0, z_mid))
    common = BRepAlgoAPI_Common(edge.wrapped, solid.wrapped)
    common.Build()
    pieces = cq.Shape.cast(common.Shape()).Edges()
    arcs = []
    for e in pieces:
        arcs.append(e.Length() / radius)
    return arcs


def _inv(a):
    return math.tan(a) - a


def measure_gear(cq, gear, solid, z_mid):
    m, z, a0 = gear.m, gear.z, gear.a0
    r0 = m * z / 2.0
    s0 = m * (math.pi / 2.0 - gear.backlash * math.tan(a0))
    bb = solid.BoundingBox()
    # radial extent from many sections: max radius of the outline
    checks = {}
    # rotate by half a pitch so the circle seam at angle 0 falls in a tooth gap, not inside a tooth
    solid = solid.rotate((0, 0, 0), (0, 0, 1), 180.0 / z)
    pitch = _section_arcs(cq, solid, r0, z_mid)
    thick = [a * r0 for a in pitch]
    checks['teeth_counted_at_pitch_circle'] = len(pitch)
    checks['pitch_tooth_thickness_mm'] = {'min': min(thick), 'max': max(thick), 'expected': s0}
    flank = []
    rb = r0 * math.cos(a0)
    lo = max(rb, gear.rd) + .05 * m
    hi = gear.ra - .05 * m
    for k in range(6):
        r = lo + (hi - lo) * k / 5
        arcs = _section_arcs(cq, solid, r, z_mid)
        ar = math.acos(r0 * math.cos(a0) / r)
        expected = 2 * r * (s0 / (2 * r0) + _inv(a0) - _inv(ar))
        meas = [a * r for a in arcs]
        flank.append({'radius_mm': r, 'arcs': len(arcs), 'thickness_mm_min': min(meas), 'thickness_mm_max': max(meas),
                      'expected_mm': expected})
    checks['involute_thickness'] = flank
    # tip and root: circles just outside the tip and just inside the root must be empty / full
    out = _section_arcs(cq, solid, gear.ra + 1e-3 * m, z_mid)
    root_full = _section_arcs(cq, solid, gear.rr - 1e-3 * m, z_mid)
    checks['material_outside_tip_rad'] = sum(out)
    checks['root_circle_material_fraction'] = sum(root_full) / (2 * math.pi)
    checks['bbox_xy_halfwidth_mm'] = max(abs(bb.xmin), abs(bb.xmax), abs(bb.ymin), abs(bb.ymax))
    checks['tip_radius_mm'] = gear.ra
    checks['root_radius_mm'] = gear.rr
    checks['dedendum_radius_mm'] = gear.rd
    checks['base_radius_mm'] = rb
    return checks


def mass_props(solid, density):
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.gp import gp_Ax1, gp_Pnt, gp_Dir
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(solid.wrapped, props)
    vol_mm3 = props.Mass()
    c = props.CentreOfMass()
    j_mm5 = props.MomentOfInertia(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))
    vol = vol_mm3 * MM ** 3
    return {'volume_m3': vol, 'mass_kg': density * vol, 'polar_inertia_kg_m2': density * j_mm5 * MM ** 5,
            'centroid_m': [c.X() * MM, c.Y() * MM, c.Z() * MM]}


def main():
    spec = json.load(sys.stdin)
    t0 = time.time()
    import cadquery as cq
    from cq_gears import SpurGear
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp

    m = spec['module_m'] / MM
    z1, z2 = spec['teeth']
    width = spec['width_m'] / MM
    bore = spec['bore_m'] / MM
    alpha = spec.get('pressure_angle_deg', 20.0)
    density = spec['density_kg_m3']
    out_dir = spec.get('step_dir')
    backlash = spec.get('cq_gears_backlash', 0.0)  # cq_gears: tooth thickness s0 = m*(pi/2 - backlash*tan(alpha))
    g1 = SpurGear(m, z1, width, pressure_angle=alpha, backlash=backlash)
    g2 = SpurGear(m, z2, width, pressure_angle=alpha, backlash=backlash)
    s1 = g1.build(bore_d=bore)
    s2 = g2.build(bore_d=bore)
    s1, s2 = s1.val() if hasattr(s1, 'val') else s1, s2.val() if hasattr(s2, 'val') else s2
    z_mid = width / 2.0
    result = {'gears': []}
    for g, s, name in ((g1, s1, 'driver'), (g2, s2, 'driven')):
        entry = {'name': name, 'teeth': g.z, 'valid_solid': bool(s.isValid()),
                 'geometry': measure_gear(cq, g, s, z_mid), 'mass': mass_props(s, density)}
        R = m * g.z / 2 * MM; r = bore / 2 * MM; w = width * MM
        mg = density * math.pi * (R * R - r * r) * w
        entry['pitch_annulus_proxy'] = {'mass_kg': mg, 'polar_inertia_kg_m2': .5 * mg * (R * R + r * r)}
        if out_dir:
            import os
            path = os.path.join(out_dir, f'{name}_z{g.z}.step')
            cq.exporters.export(cq.Workplane().add(s), path)
            back = cq.importers.importStep(path).val()
            p = GProp_GProps(); BRepGProp.VolumeProperties_s(back.wrapped, p)
            entry['step'] = {'file': os.path.basename(path), 'reimported_volume_m3': p.Mass() * MM ** 3}
        result['gears'].append(entry)

    a_nom = m * (z1 + z2) / 2.0
    tau2 = 2 * math.pi / z2
    psi = math.pi - tau2 / 2.0  # a driven-gear gap faces the driver tooth at angle 0
    sweeps = []
    for label, da in (('nominal', 0.0), ('reduced_center', -spec.get('center_delta_m', 0.0) / MM),
                      ('increased_center', spec.get('center_delta_m', 0.0) / MM)):
        if label != 'nominal' and not spec.get('center_delta_m'):
            continue
        a = a_nom + da
        rows = []
        n = spec.get('mesh_samples', 12)
        tau1 = 2 * math.pi / z1
        for k in range(n):
            th1 = tau1 * k / n
            th2 = psi - th1 * z1 / z2
            A = s1.rotate((0, 0, 0), (0, 0, 1), math.degrees(th1))
            B = s2.rotate((0, 0, 0), (0, 0, 1), math.degrees(th2)).translate((a, 0, 0))
            com = BRepAlgoAPI_Common(A.wrapped, B.wrapped); com.Build()
            p = GProp_GProps(); BRepGProp.VolumeProperties_s(com.Shape(), p)
            dist = BRepExtrema_DistShapeShape(A.wrapped, B.wrapped); dist.Perform()
            rows.append({'theta1_rad': th1, 'theta2_rad': th2, 'common_volume_mm3': p.Mass(),
                         'min_distance_mm': dist.Value() if dist.IsDone() else None})
        sweeps.append({'case': label, 'center_distance_m': a * MM, 'rows': rows})
    result['mesh'] = {'nominal_center_distance_m': a_nom * MM, 'driven_phase_rad': psi, 'sweeps': sweeps}
    result['backend'] = {'cq_gears': _version('cq_gears'), 'cadquery': _version('cadquery'),
                         'cadquery-ocp': _version('cadquery-ocp'), 'python': sys.version.split()[0]}
    result['units'] = {'internal': 'mm', 'outputs': 'SI unless the key ends in _mm or _mm3'}
    result['wall_time_s'] = time.time() - t0
    print(json.dumps(result))


if __name__ == '__main__':
    main()
