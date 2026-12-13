"""E042: 2D deliverables (DXF profile and a dimensioned DXF drawing) from verified STEP gear solids.

Run with the cad interpreter:  python -m mechforge.drawings OUT_DIR
Reads the E028 run2 gear STEP files and request. For each gear it writes
  <name>_profile.dxf   section of the solid at mid face width (as exported by CadQuery), mm
  <name>_drawing.dxf   that profile, a side view, dimensions and a notes block, mm
and then measures both files again with ezdxf, independently of the CAD kernel (verify()).
Fits, tolerances, surface finish and material grade have no sourced data in this project, so the
drawings say "not specified" instead of inventing values. Not a manufacturing drawing.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'evidence/e028-transmission/run2'
GEARS = (('driver_z36', 0), ('driven_z18', 1))
TOL = {'area_rel': 1e-4, 'tip_mm': 1e-3, 'bore_mm': 1e-6, 'dimension_mm': 1e-9}  # declared before the E042 run


def params():
    req = json.loads((RUN / '2_gears/request.json').read_text())['spec']
    res = json.loads((RUN / '2_gears/result.json').read_text())
    m = req['module_m'] * 1e3; out = {}
    for name, i in GEARS:
        z = req['teeth'][i]; geo = res['gears'][i]['geometry']
        out[name] = {'teeth': z, 'module_mm': m, 'pressure_angle_deg': req['pressure_angle_deg'], 'face_mm': req['width_m'] * 1e3,
                     'bore_mm': req['bore_m'] * 1e3, 'pitch_diameter_mm': m * z, 'tip_diameter_mm': 2 * geo['tip_radius_mm'],
                     'mate_teeth': req['teeth'][1 - i], 'center_distance_mm': m * sum(req['teeth']) / 2, 'step': f'2_gears/cad/{name}.step'}
    return out


def make(out):
    import cadquery as cq
    import ezdxf
    from ezdxf.addons import Importer
    out = Path(out); out.mkdir(parents=True, exist_ok=False); report = {'cadquery': cq.__version__, 'ezdxf': ezdxf.__version__, 'gears': {}}
    for name, p in params().items():
        solid = cq.importers.importStep(str(RUN / p['step'])); v = solid.val()
        section = solid.section(p['face_mm'] / 2)
        cq.exporters.exportDXF(section, str(out / f'{name}_profile.dxf'))
        report['gears'][name] = {**p, 'cad_volume_mm3': v.Volume(), 'cad_section_area_mm2': section.val().Area(),
                                 'cad_area_from_volume_mm2': v.Volume() / p['face_mm']}
        doc = ezdxf.new('R2010', setup=True); doc.units = ezdxf.units.MM; doc.header['$INSUNITS'] = 4; msp = doc.modelspace()
        src = ezdxf.readfile(out / f'{name}_profile.dxf'); imp = Importer(src, doc); imp.import_modelspace(); imp.finalize()
        doc.layers.add('SIDE'); doc.layers.add('HIDDEN', linetype='DASHED'); doc.layers.add('DIM'); doc.layers.add('NOTES')
        r, b, w = p['tip_diameter_mm'] / 2, p['bore_mm'] / 2, p['face_mm']; x0 = r + 8
        msp.add_lwpolyline([(x0, -r), (x0 + w, -r), (x0 + w, r), (x0, r)], close=True, dxfattribs={'layer': 'SIDE'})
        for y in (-b, b):
            msp.add_line((x0, y), (x0 + w, y), dxfattribs={'layer': 'HIDDEN'})
        msp.add_line((-r - 2, 0), (r + 2, 0), dxfattribs={'layer': 'SIDE', 'linetype': 'CENTER'})
        msp.add_line((0, -r - 2), (0, r + 2), dxfattribs={'layer': 'SIDE', 'linetype': 'CENTER'})
        da = {'layer': 'DIM'}; ov = {'dimtxt': .8, 'dimasz': .6, 'dimdec': 3, 'dimlfac': 1.}  # style EZDXF scales by 100 (m to cm) by default
        msp.add_linear_dim(base=(x0 + w + 3, 0), p1=(x0 + w, -r), p2=(x0 + w, r), angle=90, override=ov, dxfattribs=da).render()
        msp.add_linear_dim(base=(x0 - 3, 0), p1=(x0, -b), p2=(x0, b), angle=90, override=ov, dxfattribs=da).render()
        msp.add_linear_dim(base=(0, -r - 2.5), p1=(x0, -r), p2=(x0 + w, -r), override=ov, dxfattribs=da).render()
        notes = '\\P'.join([
            f'MechForge E042 - {name} (from {p["step"]}, E028 run2)', 'Spur gear, involute, full depth (CQ Gears geometry)',
            f'Module {p["module_mm"]:g} mm   Teeth {p["teeth"]}   Pressure angle {p["pressure_angle_deg"]:g} deg',
            f'Pitch dia {p["pitch_diameter_mm"]:g} mm   Tip dia {p["tip_diameter_mm"]:g} mm   Face {p["face_mm"]:g} mm   Bore {p["bore_mm"]:g} mm',
            f'Mates with z={p["mate_teeth"]} at nominal centre distance {p["center_distance_mm"]:g} mm',
            'Units mm. Profile = section at mid face width.',
            'Tolerances, fits, finish, heat treatment: NOT SPECIFIED (no sourced data)',
            'Material: NOT SPECIFIED (screens assumed steel, 7850 kg/m3, E 200 GPa)',
            'Preliminary drawing from a computational screen. Not for manufacture; needs engineering review.'])
        msp.add_mtext(notes, dxfattribs={'layer': 'NOTES', 'char_height': .7, 'insert': (-r, -r - 6)})
        doc.saveas(out / f'{name}_drawing.dxf')
    (out / 'make.json').write_text(json.dumps(report, indent=1) + '\n')
    return report


def _loops(entities, flat):
    """Chain flattened entity paths into closed loops by matching end points; returns (loops, open_count)."""
    from ezdxf import path
    pieces, loops = [], []
    for e in entities:
        # circles: exact points on the circle (ezdxf's path form of a circle is a 4-Bezier approximation,
        # about 2.8e-4 too large in area, found in the E042 smoke run); splines: path form is exact
        src = e.flattening(flat) if e.dxftype() == 'CIRCLE' else path.make_path(e).flattening(flat)
        pts = [(v.x, v.y) for v in src]
        if e.dxftype() == 'CIRCLE' or math.dist(pts[0], pts[-1]) < 1e-9:
            loops.append(pts)
        else:
            pieces.append(pts)
    while pieces:
        loop = pieces.pop(); progress = True
        while progress and math.dist(loop[0], loop[-1]) > 1e-6:
            progress = False
            for k, pc in enumerate(pieces):
                if math.dist(loop[-1], pc[0]) < 1e-6:
                    loop += pc[1:]; pieces.pop(k); progress = True; break
                if math.dist(loop[-1], pc[-1]) < 1e-6:
                    loop += pc[::-1][1:]; pieces.pop(k); progress = True; break
        if math.dist(loop[0], loop[-1]) > 1e-6:
            return loops, 1 + len(pieces)
        loops.append(loop)
    return loops, 0


def _area(pts):
    return .5 * abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])))


def verify(out):
    import ezdxf
    out = Path(out); made = json.loads((out / 'make.json').read_text()); res = {'tolerances': TOL, 'gears': {}}
    for name, p in made['gears'].items():
        prof = ezdxf.readfile(out / f'{name}_profile.dxf'); draw = ezdxf.readfile(out / f'{name}_drawing.dxf')
        audits = [d.audit() for d in (prof, draw)]
        ents = list(prof.modelspace()); loops, open_count = _loops(ents, 1e-4)
        loops.sort(key=_area, reverse=True); areas = [_area(l) for l in loops]
        rmax = max(math.hypot(x, y) for x, y in loops[0]) if loops else float('nan')
        bore = [e for e in ents if e.dxftype() == 'CIRCLE']
        net = areas[0] - sum(areas[1:]) if areas else float('nan')
        dims = sorted(d.get_measurement() for d in draw.modelspace().query('DIMENSION'))
        want = sorted([p['tip_diameter_mm'], p['bore_mm'], p['face_mm']])
        shown = sorted(float(t.text.replace(',', '.')) for dim in draw.modelspace().query('DIMENSION')
                       for t in draw.blocks.get(dim.dxf.geometry) if t.dxftype() in ('MTEXT', 'TEXT'))
        copied = len([e for e in draw.modelspace() if e.dxftype() in ('SPLINE', 'CIRCLE')]) == len(ents)
        g = {'profile_entities': len(ents), 'closed_loops': len(loops), 'open_chains': open_count, 'net_area_mm2': net,
             'cad_area_from_volume_mm2': p['cad_area_from_volume_mm2'], 'area_rel_error': abs(net - p['cad_area_from_volume_mm2']) / p['cad_area_from_volume_mm2'],
             'max_profile_radius_mm': rmax, 'tip_error_mm': abs(2 * rmax - p['tip_diameter_mm']),
             'bore_diameter_mm': 2 * bore[0].dxf.radius if len(bore) == 1 else None, 'dimension_values_mm': dims, 'dimension_text_shown': shown, 'expected_dimensions_mm': want,
             'profile_copied_into_drawing': copied, 'audit_errors': [a.has_errors for a in audits], 'insunits': [d.header.get('$INSUNITS') for d in (prof, draw)]}
        g['checks'] = {'two_closed_loops': len(loops) == 2 and open_count == 0, 'area': g['area_rel_error'] <= TOL['area_rel'],
                       'tip': g['tip_error_mm'] <= TOL['tip_mm'], 'bore': g['bore_diameter_mm'] is not None and abs(g['bore_diameter_mm'] - p['bore_mm']) <= TOL['bore_mm'],
                       'dimensions': len(dims) == 3 and all(abs(a - b) <= TOL['dimension_mm'] for a, b in zip(dims, want)),
                       'dimension_text': len(shown) == 3 and all(abs(a - b) <= 5e-4 for a, b in zip(shown, want)),
                       'profile_in_drawing': copied, 'no_audit_errors': not any(g['audit_errors']), 'units_mm': g['insunits'] == [4, 4]}
        res['gears'][name] = g
    res['failed_checks'] = [f'{n}:{k}' for n, g in res['gears'].items() for k, ok in g['checks'].items() if not ok]
    res['status'] = 'checks_passed' if not res['failed_checks'] else 'checks_failed'
    (out / 'verify.json').write_text(json.dumps(res, indent=1) + '\n')
    return res


if __name__ == '__main__':
    make(sys.argv[1]); r = verify(sys.argv[1])
    print(json.dumps({'status': r['status'], 'failed_checks': r['failed_checks']}))
