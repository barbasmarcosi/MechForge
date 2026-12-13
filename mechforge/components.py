"""E018: bearing and fastener component records from CQ Warehouse (cad profile).

cq_warehouse builds the solids from its own tables. MechForge keeps a component record with:
- identity (class, size, table or standard name, cq_warehouse version) and boundary dimensions
  converted to SI at the boundary;
- measured solid dimensions (bounding box, distance from the axis to material) compared with the
  table row; STEP export and re-import (valid solid, same volume);
- for 6xx deep-groove bearings with a one-digit bore code, the ISO 15 bore-code rule (bore = digit mm);
- modelled mass at an assumed density next to the table mass, reported only.
Load ratings, fatigue limits, speeds and life are NOT carried into the record (they remain only in
the raw worker output for provenance): the tables that
ship with cq_warehouse do not identify the source document or edition, so they are listed as
withheld and must come from the manufacturer's catalogue before any rating calculation.
Dimensional tolerance (1e-4 mm) is a CAD modelling tolerance, not a fit or manufacturing class.
"""
import math
import re

from .backends import run_worker

MM = 1e-3
TOL_MM = 1e-4
WITHHELD = ('C', 'C0', 'Pu', 'Speed-reference', 'Speed-limit', 'kr', 'f0')
KINDS = {'bearing', 'screw', 'nut'}


def _check(spec):
    if set(spec) - {'items', 'density_kg_m3', 'shaft_diameter_m', 'timeout_s', 'bearing_solids'} or 'items' not in spec:
        raise ValueError('components spec: items, density_kg_m3, shaft_diameter_m, timeout_s, bearing_solids')
    if spec.get('bearing_solids', 'fused') not in ('fused', 'separate'):
        raise ValueError('bearing_solids is fused (cq_warehouse as built) or separate (rings and balls as distinct solids)')
    ids = set()
    for it in spec['items']:
        if it.get('kind') not in KINDS or not re.fullmatch(r'[a-z0-9_]{1,40}', str(it.get('id', ''))) or it['id'] in ids:
            raise ValueError('each item needs a unique lowercase id and kind bearing|screw|nut')
        ids.add(it['id'])
        if not re.fullmatch(r'[A-Z][A-Za-z]{2,60}', it.get('class', '')):
            raise ValueError('class must be a cq_warehouse class name')


def _span(bb, axis):
    return bb[axis][1] - bb[axis][0]


def search(spec, artifacts=None):
    _check(spec)
    payload = {'items': spec['items'], 'bearing_solids': spec.get('bearing_solids', 'fused')}
    if artifacts is not None:
        (artifacts / 'cad').mkdir(parents=True, exist_ok=True)
        payload['step_dir'] = str((artifacts / 'cad').resolve())
    run = run_worker('cad', 'cq_components.py', payload, spec['timeout_s'])
    limitations = ['Dimensions come from tables shipped with cq_warehouse 0.8.0 and are checked against the '
                   'generated solids, not against the standards or manufacturer catalogues themselves.',
                   'Simplified geometry (no threads, idealised raceways and balls); modelled mass uses an assumed '
                   'uniform density. No load rating, life, speed, fit, preload or lubrication data is used.']
    if run['status'] != 'executed':
        return {'schema_version': 1, 'backend': {}, 'worker_run': {k: v for k, v in run.items() if k != 'output'},
                'summary': {'status': 'backend_' + run['status'], 'failed_checks': []}, 'limitations': limitations}
    out = run.pop('output')
    records, checks = [], []
    def gate(item, name, value, limit, ok):
        checks.append({'check': item + ':' + name, 'value': value, 'limit': limit, 'passed': bool(ok)})
    for it in out['items']:
        rec = {'id': it['id'], 'kind': it['kind'], 'class': it['class'], 'size': it['size'],
               'table': it['standard_or_table'], 'source': 'cq_warehouse ' + str(out['backend']['cq_warehouse'])}
        if it['status'] != 'built':
            gate(it['id'], 'built', it.get('error'), 'built', False); rec['status'] = 'error'; records.append(rec); continue
        row, meas = it['table_row'], it['measured']; bb = meas['bbox_mm']
        gate(it['id'], 'valid_solids', meas['all_valid'], True, meas['all_valid'])
        if it['kind'] == 'bearing':
            dims = {'bore_d_m': row['d'] * MM, 'outer_D_m': row['D'] * MM, 'width_B_m': row['B'] * MM}
            pairs = [('bore_d', 2 * meas['axis_to_material_mm'], row['d']), ('outer_D', _span(bb, 'x'), row['D']),
                     ('outer_D_y', _span(bb, 'y'), row['D']), ('width_B', _span(bb, 'z'), row['B'])]
            des = str(row.get('Designation', '')).replace('*', '').strip()
            rec['designation'] = des
            m = re.fullmatch(r'6(\d)(\d)', des)
            if m:
                gate(it['id'], 'iso15_bore_code', row['d'], int(m.group(2)), row['d'] == int(m.group(2)))
            if 'shaft_diameter_m' in spec:
                gate(it['id'], 'bore_equals_shaft_m', row['d'] * MM, spec['shaft_diameter_m'],
                     abs(row['d'] * MM - spec['shaft_diameter_m']) <= 1e-9)
            rec['withheld_table_columns'] = [k for k in WITHHELD if k in row]
            if 'mass' in row:
                rec['table_mass_kg'] = row['mass']
        elif it['kind'] == 'screw':
            dims = {'head_diameter_dk_m': row['dk'] * MM, 'head_height_k_m': row['k'] * MM,
                    'socket_s_m': row['s'] * MM, 'length_m': it['length_mm'] * MM}
            pairs = [('head_dk', _span(bb, 'x'), row['dk']), ('head_k', bb['z'][1], row['k']),
                     ('length', -bb['z'][0], it['length_mm'])]
        else:
            dims = {'across_flats_s_m': row['s'] * MM, 'height_m_m': row['m'] * MM}
            pairs = [('across_flats_s', min(_span(bb, 'x'), _span(bb, 'y')), row['s']), ('height_m', _span(bb, 'z'), row['m'])]
            nominal = float(re.match(r'M([\d.]+)', it['size']).group(1))
            pairs.append(('hole_diameter', 2 * meas['axis_to_material_mm'], nominal))
        for name, measured, table in pairs:
            err = abs(measured - table)
            gate(it['id'], name + '_error_mm', err, TOL_MM, err <= TOL_MM)
        if 'step' in it:
            rel = abs(it['step']['reimported_volume_m3'] - meas['volume_m3']) / meas['volume_m3']
            gate(it['id'], 'step_reimport_volume_rel', rel, 1e-9, rel <= 1e-9)
            if 'reimported_all_valid' in it['step']:
                gate(it['id'], 'step_reimport_valid', it['step']['reimported_all_valid'], True, it['step']['reimported_all_valid'])
                gate(it['id'], 'step_reimport_solid_count', it['step']['reimported_solids'], meas['solids'],
                     it['step']['reimported_solids'] == meas['solids'])
            rec['step'] = 'cad/' + it['step']['file']
        if 'fused_volume_m3' in it:
            # separate rings and balls must add up to cq_warehouse's own fused bearing; 1e-6 relative was set
            # after the first measurement (2.8e-8), as a boolean-cut tolerance
            rel = abs(meas['volume_m3'] - it['fused_volume_m3']) / it['fused_volume_m3']
            gate(it['id'], 'separate_vs_fused_volume_rel', rel, 1e-6, rel <= 1e-6)
            rec['bearing_solids'] = 'separate'; rec['solids'] = meas['solids']
        rec['dimensions'] = dims
        rec['modelled_volume_m3'] = meas['volume_m3']
        rec['modelled_mass_kg'] = spec['density_kg_m3'] * meas['volume_m3']
        rec['status'] = 'recorded'
        records.append(rec)
    failed = [c['check'] for c in checks if not c['passed']]
    return {'schema_version': 1, 'backend': out['backend'], 'worker_run': run, 'raw_items': out['items'],
            'components': records, 'checks': checks,
            'summary': {'status': 'checks_passed' if not failed else 'checks_failed', 'failed_checks': failed},
            'limitations': limitations}
