"""Longitudinal drawing for the checked shaft zones, read back with ezdxf."""
import math

from .shaft_drawing import FITS


def write(zones, path, tol):
    import ezdxf

    doc = ezdxf.new('R2010', setup=True)
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    for name in ('SHAFT', 'DIM', 'NOTES'):
        doc.layers.add(name)
    lower = [(x, -d/2) for _, lo, hi, d in zones for x in (lo, hi)]
    outline = lower + [(x, -y) for x, y in reversed(lower)]
    msp.add_lwpolyline(outline, close=True, dxfattribs={'layer': 'SHAFT'})
    left, right = zones[0][1], zones[-1][2]
    radius = max(z[3] for z in zones)/2
    msp.add_line((left-2, 0), (right+2, 0), dxfattribs={'layer': 'SHAFT', 'linetype': 'CENTER'})
    overrides = {'dimtxt': .65, 'dimasz': .5, 'dimdec': 3, 'dimlfac': 1.}
    msp.add_linear_dim(base=(left, radius+2), p1=(left, radius), p2=(right, radius), angle=0,
                       override=overrides, dxfattribs={'layer': 'DIM'}).render()
    stations = [((lo+hi)/2) for name, lo, hi, _ in zones if 'journal' in name]
    msp.add_linear_dim(base=(left, radius+5), p1=(stations[0], 0), p2=(stations[1], 0), angle=0,
                       override=overrides, dxfattribs={'layer': 'DIM'}).render()
    rows = [f'{name}: {lo:.3f} to {hi:.3f} mm, dia {d:.3f} mm' for name, lo, hi, d in zones]
    callouts = [FITS[k]['callout'] for k in ('bearing_seat', 'gear_seat')]
    limits = [FITS[k]['limits_mm'] for k in ('bearing_seat', 'gear_seat')]
    notes = ['Driven shaft axial profile (axial coordinate from gear midplane)', *rows,
             *(f'{callout}: size limits {lo:.3f} to {hi:.3f} mm.' for callout, (lo, hi) in zip(callouts, limits)),
             'Nominal STEP geometry, material grade and finishing unspecified.']
    msp.add_mtext(r'\P'.join(notes), dxfattribs={'layer': 'NOTES', 'char_height': .75,
                                                'insert': (left, -radius-3)})
    doc.saveas(path)

    read = ezdxf.readfile(path)
    audit = read.audit()
    model = read.modelspace()
    poly, = model.query('LWPOLYLINE')
    actual = list(poly.get_points('xy'))
    dims = sorted(float(entity.text.replace(',', '.')) for dim in model.query('DIMENSION')
                  for entity in read.blocks.get(dim.dxf.geometry) if entity.dxftype() in ('TEXT', 'MTEXT'))
    shown, = model.query('MTEXT')
    expected = sorted([right-left, stations[1]-stations[0]])
    checks = {
        'geometry': poly.closed and len(actual) == len(outline)
                    and all(math.dist(a, b) < tol for a, b in zip(actual, outline)),
        'dimensions': len(dims) == len(expected) and all(abs(a-b) <= .000501 for a, b in zip(dims, expected)),
        'stations_and_fits': all(note in shown.text for note in [*rows, *callouts]),
        'units_mm': read.units == ezdxf.units.MM,
        'audit': not audit.has_errors,
    }
    return {'valid': all(checks.values()), 'checks': checks, 'dimension_text_mm': dims,
            'expected_dimensions_mm': expected, 'ezdxf': ezdxf.__version__}
