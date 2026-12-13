"""build123d (OCCT 8.0) re-import of STEP files written by CadQuery (OCCT 7.9) in E018.

Usage: python -I step_interop.py STEP... > step_interop.out.json
Reports, per file: solids, shells, validity, volume and bounding box (mm, as read from the STEP).
"""
import hashlib
import importlib.metadata as md
import json
import sys

from build123d import import_step


def main(paths):
    out = {'build123d': md.version('build123d'), 'ocp': md.version('cadquery-ocp-novtk'), 'files': []}
    for p in paths:
        shape = import_step(p)
        solids = shape.solids(); bb = shape.bounding_box()
        out['files'].append({'path': p, 'sha256': hashlib.sha256(open(p, 'rb').read()).hexdigest(),
                             'solids': len(solids), 'shells': len(shape.shells()), 'is_valid': bool(shape.is_valid),
                             'volume_mm3': sum(s.volume for s in solids),
                             'solid_volumes_mm3': [s.volume for s in solids],
                             'bbox_min_mm': [bb.min.X, bb.min.Y, bb.min.Z], 'bbox_max_mm': [bb.max.X, bb.max.Y, bb.max.Z]})
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1:])
