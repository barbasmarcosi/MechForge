"""E034: read MechForge STEP files with FreeCAD (or CadQuery) and report solids, validity and volume.

Same script for both readers, so the two outputs are compared field by field:
  FreeCAD:  <mf-freecad>/bin/python -I reread.py freecad FILES... > freecad.out.json
  CadQuery: <cad venv>/bin/python -I reread.py cadquery FILES... > cadquery.out.json
Declared before running: both readers must agree on solid count and validity, and on total and
per-solid volume within 1e-6 relative.
"""
import hashlib
import json
import sys


def freecad(path):
    import FreeCAD  # noqa: F401
    import Part
    s = Part.Shape(); s.read(path)
    sol = s.Solids
    return {'solids': len(sol), 'is_valid': bool(s.isValid()) and all(x.isValid() for x in sol),
            'volume_mm3': s.Volume, 'solid_volumes_mm3': sorted(x.Volume for x in sol)}


def cadquery(path):
    import cadquery as cq
    s = cq.importers.importStep(path).val()
    sol = s.Solids()
    return {'solids': len(sol), 'is_valid': bool(s.isValid()) and all(x.isValid() for x in sol),
            'volume_mm3': s.Volume(), 'solid_volumes_mm3': sorted(x.Volume() for x in sol)}


def version(reader):
    if reader == 'freecad':
        import FreeCAD
        return {'freecad': '.'.join(FreeCAD.Version()[:3]), 'occt': __import__('Part').OCC_VERSION}
    import cadquery, OCP  # noqa: E401
    from importlib.metadata import version as v
    return {'cadquery': cadquery.__version__, 'cadquery-ocp': v('cadquery-ocp')}


def main():
    # Everything runs inside this function: importing FreeCAD clears names in the module namespace.
    import hashlib
    import json
    import sys
    reader, files = sys.argv[1], sys.argv[2:]
    if reader == 'freecad':
        sys.path.append(sys.prefix + '/lib')  # the conda package puts FreeCAD.so there
    fn = {'freecad': freecad, 'cadquery': cadquery}[reader]
    out = {'reader': reader, 'versions': version(reader), 'files': []}
    for f in files:
        out['files'].append({'path': f, 'sha256': hashlib.sha256(open(f, 'rb').read()).hexdigest(), **fn(f)})
    return json.dumps(out, indent=1)


if __name__ == '__main__':
    text = main()
    __import__('sys').stdout.write(text + '\n')
