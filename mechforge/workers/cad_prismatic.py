"""Standalone CadQuery worker (cad profile): write STEP solids for structural checks.

Request: {"step_dir": str, "parts": [{"id": str, "shape": "box"|"cylinder", ...mm dims}]}.
Box: length_mm along +X, width_mm along Y, height_mm along Z, centred on the X axis, x in [0, L].
Cylinder: length_mm along +X, diameter_mm, axis on X, x in [0, L].
Returns volumes and bounding boxes in mm, plus STEP file names.
"""
import json
import os
import sys


def main():
    spec = json.load(sys.stdin)
    import cadquery as cq
    from importlib import metadata
    out = []
    for p in spec['parts']:
        L = p['length_mm']
        if p['shape'] == 'box':
            s = cq.Workplane('YZ').rect(p['width_mm'], p['height_mm']).extrude(L).val()
        elif p['shape'] == 'cylinder':
            s = cq.Workplane('YZ').circle(p['diameter_mm'] / 2).extrude(L).val()
        else:
            raise ValueError('unknown shape')
        path = os.path.join(spec['step_dir'], p['id'] + '.step')
        cq.exporters.export(cq.Workplane().add(s), path)
        b = s.BoundingBox()
        out.append({'id': p['id'], 'file': os.path.basename(path), 'volume_mm3': s.Volume(),
                    'bbox_mm': [[b.xmin, b.xmax], [b.ymin, b.ymax], [b.zmin, b.zmax]]})
    print(json.dumps({'parts': out, 'backend': {'cadquery': metadata.version('cadquery'),
                                                'python': sys.version.split()[0]}}))


if __name__ == '__main__':
    main()
