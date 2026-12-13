"""Standalone CQ Warehouse worker (cad profile): JSON request on stdin, JSON result on stdout.

Builds catalogue-style bearings and fasteners with cq_warehouse and measures the solids with
OpenCASCADE (bounding box, distance from the axis to the solid, volume). Returns the raw table row
cq_warehouse used, so the caller can compare it with the measured solid. Millimetres inside;
SI keys carry their unit in the name.
"""
import json
import os
import sys
import time

MM = 1e-3


def _version(name):
    from importlib import metadata
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _bbox(shape):
    b = shape.BoundingBox()
    return {'x': [b.xmin, b.xmax], 'y': [b.ymin, b.ymax], 'z': [b.zmin, b.zmax]}


def _axis_distance(cq, shape, z0, z1):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    axis = cq.Edge.makeLine(cq.Vector(0, 0, z0), cq.Vector(0, 0, z1))
    d = BRepExtrema_DistShapeShape(axis.wrapped, shape.wrapped)
    d.Perform()
    return d.Value() if d.IsDone() else None


def _export(cq, shape, folder, name):
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    path = os.path.join(folder, name + '.step')
    cq.exporters.export(cq.Workplane().add(shape), path)
    back = cq.importers.importStep(path)
    vol = 0.0
    for s in back.vals():
        p = GProp_GProps(); BRepGProp.VolumeProperties_s(s.wrapped, p); vol += p.Mass()
    solids = [x for v in back.vals() for x in v.Solids()]
    return {'file': os.path.basename(path), 'reimported_volume_m3': vol * MM ** 3,
            'reimported_solids': len(solids), 'reimported_all_valid': all(x.isValid() for x in solids)}


def _bearing_parts(cq, part):
    """The bearing as separate valid solids: rings and balls from cq_warehouse's own sections and roller.

    cq_warehouse fuses plain rectangular rings with balls that overlap them, giving one solid whose single
    shell does not survive STEP export (E018). Here the balls are cut from the rings instead, so the parts
    do not overlap and their union is cq_warehouse's fused shape. Only for open bearings with rollers.
    """
    from cadquery import Workplane, Location, Vector
    outer = Workplane('XZ').add(part.outer_race_section().val()).toPending().revolve().val()
    inner = Workplane('XZ').add(part.inner_race_section().val()).toPending().revolve().val()
    locs = Workplane('XY').polarArray(part.race_center_radius, 0, 360, part.roller_count).vals()
    rollers = [part.roller().located(l * Location(Vector(0, 0, part.bearing_dict['B'] / 2))) for l in locs]
    cut = cq.Compound.makeCompound(rollers)
    return [outer.cut(cut), inner.cut(cut)] + rollers


def main():
    spec = json.load(sys.stdin)
    t0 = time.time()
    import cadquery as cq
    from cq_warehouse import bearing, fastener
    folder = spec.get('step_dir')
    out = []
    for item in spec['items']:
        cls = getattr(bearing if item['kind'] == 'bearing' else fastener, item['class'])
        entry = {'id': item['id'], 'kind': item['kind'], 'class': item['class'], 'size': item['size'],
                 'standard_or_table': item['type']}
        try:
            if item['kind'] == 'bearing':
                part = cls(size=item['size'], bearing_type=item['type'])
                entry['table_row'] = {k: v for k, v in part.bearing_dict.items()}
            elif item['kind'] == 'screw':
                part = cls(size=item['size'], length=item['length_mm'], fastener_type=item['type'], simple=True)
                entry['table_row'] = dict(part.screw_data); entry['length_mm'] = item['length_mm']
            else:
                part = cls(size=item['size'], fastener_type=item['type'], simple=True)
                entry['table_row'] = dict(part.nut_data)
            solids = part.Solids() if hasattr(part, 'Solids') else [part]
            if item['kind'] == 'bearing' and spec.get('bearing_solids') == 'separate' and not part.capped:
                entry['fused_volume_m3'] = sum(x.Volume() for x in solids) * MM ** 3
                solids = _bearing_parts(cq, part); entry['bearing_solids'] = 'separate'
            shape = cq.Compound.makeCompound(solids)
            bb = _bbox(shape)
            entry['measured'] = {'bbox_mm': bb, 'volume_m3': shape.Volume() * MM ** 3, 'solids': len(solids),
                                 'all_valid': all(s.isValid() for s in solids)}
            if item['kind'] in ('bearing', 'nut'):
                entry['measured']['axis_to_material_mm'] = _axis_distance(cq, shape, bb['z'][0] - 1, bb['z'][1] + 1)
            if folder:
                entry['step'] = _export(cq, shape, folder, item['id'])
            entry['status'] = 'built'
        except Exception as exc:  # reported per item, never hidden
            entry['status'] = 'error'; entry['error'] = type(exc).__name__ + ': ' + str(exc)[:500]
        out.append(entry)
    print(json.dumps({'items': out, 'backend': {'cq_warehouse': _version('cq_warehouse'), 'cadquery': _version('cadquery'),
                      'cadquery-ocp': _version('cadquery-ocp'), 'python': sys.version.split()[0]},
                      'wall_time_s': time.time() - t0}, default=str))


if __name__ == '__main__':
    main()
