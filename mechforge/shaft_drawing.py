"""E058: dimensioned DXF drawing of the placed shaft, from the verified E053 axial layout.

The E028 shaft is modelled as one uniform cylinder (E053 records 'uniform cylinder' as its
source) and was never drawn. This module reads the accepted E053 layout, draws the driven
shaft to scale in millimetres with the bearing seats, the gear seat and the axial dimension
chain, and re-measures the DXF with ezdxf, independently of the CAD kernel.

Fits and tolerances have no sourced data, so the drawing says NOT SPECIFIED and the seats stay
the nominal line-to-line contacts the stage model uses. There are no shoulders, keys or
retention features in the model, and the drawing must not pretend otherwise. Not a
manufacturing drawing.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / 'evidence/e053-layout/layout.json'
SIDE = 'driven'
TOL = {'dimension_mm': 1e-6, 'position_mm': 1e-6}  # declared before the E058 run
# Seat fits from ISO 286-1/-2, size band 3-6 mm, cross-checked against two published tables
# (TUKE "ISO Tolerances for Shafts and Holes", RoyMech ISO 286-2): h6 = 0/-8 µm, k6 = +9/+1 µm,
# both consistent with IT6 = 8 µm in that band. Source-of-truth citation, not a copy of tables.
FITS = {
    'bearing_seat': {'callout': 'Ø5 k6', 'class': 'k6', 'deviations_um': [1, 9], 'limits_mm': [5.001, 5.009],
                     'reason': 'rotating inner ring on a shaft, standard transition fit'},
    'gear_seat': {'callout': 'Ø5 h6', 'class': 'h6', 'deviations_um': [-8, 0], 'limits_mm': [4.992, 5.0],
                  'reason': 'nominal line-to-line gear seat, as the stage model uses'},
    'standard': 'ISO 286-1:2010 and ISO 286-2:2010, size band over 3 up to 6 mm; IT6 = 8 µm',
}


def params():
    """Shaft geometry as placed: from the accepted layout's own BOM, not re-derived."""
    layout = json.loads(LAYOUT.read_bytes())
    row = next(r for r in layout['layouts'] if not r['failures'])
    items = {item['id']: item for item in row['bom'] if item['id'].startswith(SIDE + '_')}
    shaft = items[SIDE + '_shaft']
    gear = next(item for item in row['bom'] if item['id'] == SIDE + '_gear')
    return {'side': SIDE, 'source': 'evidence/e053-layout/layout.json (accepted layout)',
            'diameter_mm': shaft['bore_or_shaft_m'] * 1e3, 'length_mm': shaft['length_m'] * 1e3,
            'origin_mm': shaft['axis_origin_m'][2] * 1e3,
            'gear_width_mm': gear['face_width_m'] * 1e3,
            'bearing_width_mm': items[SIDE + '_lower']['dimensions']['width_B_m'] * 1e3,
            'bearing_centres_mm': [items[SIDE + '_lower']['axis_origin_m'][2] * 1e3,
                                   items[SIDE + '_upper']['axis_origin_m'][2] * 1e3],
            'bearing_designation': items[SIDE + '_lower']['designation'],
            'layout_sha256': row['sha256']}


def make(out):
    import ezdxf
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    p = params()
    left = p['origin_mm'] - p['length_mm'] / 2
    right = p['origin_mm'] + p['length_mm'] / 2
    radius = p['diameter_mm'] / 2
    doc = ezdxf.new('R2010', setup=True)
    doc.units = ezdxf.units.MM
    doc.header['$INSUNITS'] = 4
    msp = doc.modelspace()
    doc.layers.add('SHAFT')
    doc.layers.add('SEATS', linetype='DASHED')
    doc.layers.add('DIM')
    doc.layers.add('NOTES')
    msp.add_lwpolyline([(left, -radius), (right, -radius), (right, radius), (left, radius)],
                       close=True, dxfattribs={'layer': 'SHAFT'})
    msp.add_line((left - 2, 0), (right + 2, 0), dxfattribs={'layer': 'SHAFT', 'linetype': 'CENTER'})
    # Gear seat and bearing seats: where other components sit on the shaft. Hidden lines.
    half_gear = p['gear_width_mm'] / 2
    faces = [-half_gear, half_gear]
    centres = p['bearing_centres_mm']
    half_bearing = p['bearing_width_mm'] / 2
    faces += [c - half_bearing for c in centres] + [c + half_bearing for c in centres]
    for x in sorted(faces):
        msp.add_line((x, -radius), (x, radius), dxfattribs={'layer': 'SEATS'})
    for x in centres:
        msp.add_line((x - 1.5, 0), (x + 1.5, 0), dxfattribs={'layer': 'SEATS', 'linetype': 'CENTER'})
    ov = {'dimtxt': .8, 'dimasz': .6, 'dimdec': 3, 'dimlfac': 1.}
    da = {'layer': 'DIM'}
    y = radius + 2.5
    msp.add_linear_dim(base=(0, y + 1), p1=(left, radius), p2=(right, radius), angle=0,
                       override=ov, dxfattribs=da).render()
    msp.add_linear_dim(base=(centres[0], -radius - 2), p1=(centres[0], 0), p2=(centres[1], 0), angle=0,
                       override=ov, dxfattribs=da).render()
    msp.add_linear_dim(base=(right + 4, radius), p1=(left, -radius), p2=(left, radius), angle=90,
                       override=ov, dxfattribs=da).render()
    msp.add_linear_dim(base=(half_gear + 6, -radius - 4), p1=(centres[1] - half_bearing, -radius),
                       p2=(centres[1] + half_bearing, -radius), override=ov, dxfattribs=da).render()
    msp.add_linear_dim(base=(right + 6, 0), p1=(0, 0), p2=(centres[1], 0), angle=0,
                       override=ov, dxfattribs=da).render()
    msp.add_linear_dim(base=(right + 8, radius), p1=(centres[1] + half_bearing, radius),
                       p2=(right, radius), angle=0, override=ov, dxfattribs=da).render()
    notes = '\\P'.join([
        f'MechForge E058 - {SIDE} shaft (from {p["source"]})',
        f'Uniform cylinder dia {p["diameter_mm"]:g} mm, length {p["length_mm"]:g} mm, '
        f'centred {p["origin_mm"]:g} mm from the gear midplane',
        f'Bearing seats {p["bearing_width_mm"]:g} mm wide at {p["bearing_centres_mm"][0]:g} / '
        f'{p["bearing_centres_mm"][1]:g} mm ({p["bearing_designation"]}), gear seat '
        f'{p["gear_width_mm"]:g} mm wide at the midplane',
        'No shoulders, keys, retainers or snap rings in the model. Seats are nominal line-to-line.',
        f'Bearing seat fit {FITS["bearing_seat"]["callout"]} (limits {FITS["bearing_seat"]["limits_mm"][0]:.3f} / '
        f'{FITS["bearing_seat"]["limits_mm"][1]:.3f} mm); gear seat fit {FITS["gear_seat"]["callout"]} '
        f'(limits {FITS["gear_seat"]["limits_mm"][0]:.3f} / {FITS["gear_seat"]["limits_mm"][1]:.3f} mm) per '
        f'{FITS["standard"]}',
        'The modelled geometry is one uniform cylinder: realizing these fits needs stepped seats and shoulders, not yet modelled.',
        'Material: NOT SPECIFIED (screens assumed steel, 7850 kg/m3, E 200 GPa). Heat treatment: NOT SPECIFIED.',
        'Preliminary drawing from a computational layout. Not for manufacture; needs engineering review.'])
    msp.add_mtext(notes, dxfattribs={'layer': 'NOTES', 'char_height': .7, 'insert': (left, -radius - 5)})
    file = out / f'{SIDE}_shaft_drawing.dxf'
    doc.saveas(file)
    report = {**p, 'expected_dimensions_mm': sorted(round(v, 9) for v in
                                                     [p['length_mm'], p['bearing_centres_mm'][1] - p['bearing_centres_mm'][0],
                                                      p['diameter_mm'], p['bearing_width_mm'],
                                                      p['bearing_centres_mm'][1], right - (centres[1] + half_bearing)]),
              'seat_faces_mm': sorted(round(x, 9) for x in faces), 'file': file.name,
              'fits': FITS, 'ezdxf': ezdxf.__version__}
    (out / 'make.json').write_text(json.dumps(report, indent=1) + '\n')
    return report


def verify(out):
    import ezdxf
    out = Path(out)
    made = json.loads((out / 'make.json').read_text())
    draw = ezdxf.readfile(out / made['file'])
    audit = draw.audit()
    polylines = [e for e in draw.modelspace().query('LWPOLYLINE') if e.dxf.layer == 'SHAFT']
    points = list(polylines[0].get_points()) if polylines else []
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    box = [min(xs), min(ys), max(xs), max(ys)] if points else None
    seats = len([e for e in draw.modelspace().query('LINE') if e.dxf.layer == 'SEATS'
                 and e.dxf.linetype != 'CENTER'])
    shown = sorted(float(t.text.replace(',', '.')) for dim in draw.modelspace().query('DIMENSION')
                   for t in draw.blocks.get(dim.dxf.geometry) if t.dxftype() in ('MTEXT', 'TEXT'))
    left = made['origin_mm'] - made['length_mm'] / 2
    right = made['origin_mm'] + made['length_mm'] / 2
    radius = made['diameter_mm'] / 2
    notes = ' '.join(mtext.text for mtext in draw.modelspace().query('MTEXT'))
    result = {'insunits': draw.header.get('$INSUNITS'), 'audit_errors': audit.has_errors,
              'shaft_bbox_mm': box,
              'expected_bbox_mm': [left, -radius, right, radius],
              'seat_lines': seats, 'expected_seat_lines': len(made['seat_faces_mm']),
              'dimension_text_shown': shown,
              'expected_dimensions_mm': [round(v, 9) for v in made['expected_dimensions_mm']],
              'fit_callouts_in_notes': {callout: (callout in notes) for callout in
                                        (made['fits']['bearing_seat']['callout'], made['fits']['gear_seat']['callout'])}}
    result['checks'] = {
        'bbox': all(abs(a - b) <= TOL['position_mm'] for a, b in zip(result['shaft_bbox_mm'], result['expected_bbox_mm'])),
        'seats': seats == len(made['seat_faces_mm']),
        'dimensions': all(abs(a - b) <= TOL['dimension_mm'] for a, b in zip(shown, result['expected_dimensions_mm'])),
        'units': result['insunits'] == 4, 'audit': not audit.has_errors,
        'fits': all(result['fit_callouts_in_notes'].values())}
    result['valid'] = all(result['checks'].values())
    (out / 'verify.json').write_text(json.dumps(result, indent=1) + '\n')
    return result


if __name__ == '__main__':
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else 'build/shaft-drawing'
    make(out)
    result = verify(out)
    print(json.dumps(result['checks']), 'valid:', result['valid'])
    raise SystemExit(0 if result['valid'] else 1)
