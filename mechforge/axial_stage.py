"""Nominal axial layouts from verified transmission run folders. CAD profile only."""
import argparse
from itertools import combinations
import json
import math
from pathlib import Path
import time
from importlib.metadata import version

from .run import canonical, digest, verify
from .shaft import search as shaft_search


def _support(stage, side, offset):
    """Mesh-only E014 loading. Local shaft origin is the lower bearing centre."""
    spec = stage['spec']
    winner = stage['winner']
    gear = winner['gear']
    support = spec['shaft'][side]
    station = support['span_m']/2 - offset
    if not 0 < station < support['span_m']:
        raise ValueError('Gear must be between supports')
    rpm = max(c['peak_driven_rpm'] for c in spec['stage']['cases'])
    if side == 'driver':
        rpm /= abs(spec['stage']['ratio'])
    ft, fr = gear['factored_tangential_force_n'], gear['factored_radial_force_n']
    torque = ft*gear['pitch_radius_m'][int(side == 'driven')]
    request = dict(support, schema_version=1, diameters_m=[winner['bore_m']], rpm=rpm,
                   radial_loads=[dict(x_m=station, force_n=[ft, fr])],
                   torques=[dict(x_m=0., torque_nm=torque), dict(x_m=station, torque_nm=-torque)])
    return dict(request=request, result=shaft_search(request)['candidates'][0])


def _solid_data(shape):
    return [(s.Center().toTuple(), s.Volume()) for s in shape.Solids()]


def _roundtrip(cq, parts, file):
    assembly = cq.Compound.makeCompound([s for part in parts.values() for s in part.Solids()])
    cq.exporters.export(assembly, str(file))
    restored = cq.importers.importStep(str(file)).val()
    original = _solid_data(assembly)
    remaining = _solid_data(restored)
    check = dict(valid=restored.isValid() and all(s.isValid() for s in restored.Solids()),
                 solids=len(original), restored_solids=len(remaining),
                 relative_volume_error=abs(restored.Volume()/assembly.Volume()-1))
    if len(original) == len(remaining):
        distances = []
        for center, volume in original:
            match = min(remaining, key=lambda p: (math.dist(center, p[0]), abs(volume-p[1])))
            distances.append(math.dist(center, match[0]))
            remaining.remove(match)
        check['max_centroid_error_mm'] = max(distances)
    return check


def build(root, spec, out):
    import cadquery as cq
    start = time.perf_counter()
    if type(spec['schema_version']) is not int or spec['schema_version'] != 1 or not 1 <= len(spec['bearing_offsets_m']) <= 16:
        raise ValueError('Expected layout v1 with 1..16 offsets')
    for key in ('shaft_extension_m', 'shaft_density_kg_m3', 'common_volume_mm3_max',
                'roundtrip_volume_rel_max', 'roundtrip_position_mm_max'):
        if type(spec[key]) not in (float, int) or not 0 < spec[key] < math.inf:
            raise ValueError('Invalid '+key)
    inputs = {}
    for folder in ('1_stage', '2_gears', '3_hardware'):
        if not verify(root/folder)['valid']:
            raise ValueError('Incomplete source '+folder)
        inputs[folder] = json.loads((root/folder/'result.json').read_bytes())
    stage, gears, hardware = inputs.values()
    if not stage['winner'] or any(r['summary']['status'] != 'checks_passed' for r in (gears, hardware)):
        raise ValueError('Source screen failed')
    bearing, = [c for c in hardware['components'] if c['kind'] == 'bearing']
    pair = stage['winner']['gear']
    distance = pair['center_distance_m']
    diameter = stage['winner']['bore_m']
    gear_spec = json.loads((root/'2_gears/request.json').read_bytes())['spec']
    hardware_spec = json.loads((root/'3_hardware/request.json').read_bytes())['spec']
    if (diameter != bearing['dimensions']['bore_d_m'] or diameter != gear_spec['bore_m']
            or pair['teeth'] != gear_spec['teeth'] or pair['module_m'] != gear_spec['module_m']
            or pair['pressure_angle_deg'] != gear_spec['pressure_angle_deg']
            or not math.isclose(distance, gears['mesh']['nominal_center_distance_m'])
            or bearing['bearing_solids'] != 'separate'):
        raise ValueError('Mismatched source geometry')
    width = bearing['dimensions']['width_B_m']
    phase = math.degrees(gears['mesh']['driven_phase_rad'])

    def centered(folder, relative):
        file = (root/folder/relative).resolve()
        if not file.is_relative_to((root/folder/'cad').resolve()):
            raise ValueError('Expected STEP in source CAD directory')
        shape = cq.importers.importStep(str(file)).val()
        if not shape.isValid() or not shape.Solids():
            raise ValueError('Invalid source STEP')
        box = shape.BoundingBox()
        return shape.translate((0., 0., -(box.zmin+box.zmax)/2))

    race = centered('3_hardware', bearing['step'])
    wheels = {g['name']: centered('2_gears', g['step']['path']) for g in gears['gears']}
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    for index, offsets in enumerate(spec['bearing_offsets_m']):
        parts, bom, supports, failures = {}, [], {}, []
        for i, (side, offset) in enumerate(zip(('driver', 'driven'), offsets, strict=True)):
            if type(offset) not in (float, int) or not math.isfinite(offset):
                raise ValueError('Invalid support offset')
            supports[side] = _support(stage, side, offset)
            failures.extend(side+':'+f for f in supports[side]['result']['failures'])
            span = stage['spec']['shaft'][side]['span_m']
            length = span + width + 2*spec['shaft_extension_m']
            shaft = cq.Solid.makeCylinder(500*diameter, 1000*length, (0, 0, -500*length))
            gear = wheels[side].rotate((0, 0, 0), (0, 0, 1), i*phase)
            for kind, body, z in [('gear', gear, 0.), ('shaft', shaft, offset),
                                  ('lower', race, offset-span/2), ('upper', race, offset+span/2)]:
                name = side+'_'+kind
                xyz = [i*distance, 0., z]
                parts[name] = body.translate(tuple(1000*v for v in xyz))
                item = dict(id=name, axis_origin_m=xyz, axis=[0, 0, 1], bore_or_shaft_m=diameter,
                            rotation_deg=i*phase if kind == 'gear' else 0., volume_m3=body.Volume()*1e-9)
                if kind == 'shaft':
                    item.update(length_m=length, density_kg_m3=spec['shaft_density_kg_m3'], source='uniform cylinder')
                elif kind == 'gear':
                    record = next(g for g in gears['gears'] if g['name'] == side)
                    item.update(density_kg_m3=gear_spec['density_kg_m3'], source='2_gears/'+record['step']['path'],
                                teeth=record['teeth'], face_width_m=gear_spec['width_m'])
                else:
                    item.update(density_kg_m3=hardware_spec['density_kg_m3'], source='3_hardware/'+bearing['step'],
                                dimensions=bearing['dimensions'], designation=bearing['designation'],
                                table_mass_kg=bearing['table_mass_kg'], rating_status='withheld')
                item['modelled_mass_kg'] = item['volume_m3']*item['density_kg_m3']
                bom.append(item)
        overlaps = {}
        for a, b in combinations(parts, 2):
            left, right = parts[a], parts[b]
            x, y = left.BoundingBox(), right.BoundingBox()
            disjoint = any(getattr(x, k+'max') < getattr(y, k+'min') or
                           getattr(y, k+'max') < getattr(x, k+'min') for k in 'xyz')
            volume = 0. if disjoint else left.intersect(right).Volume()
            if not math.isfinite(volume) or volume < 0:
                raise ValueError('Invalid common volume')
            overlaps[a+'/'+b] = volume
            if volume > spec['common_volume_mm3_max']:
                failures.append('overlap:'+a+'/'+b)
        file = out/f'layout-{index}.step'
        check = _roundtrip(cq, parts, file)
        if (not check['valid'] or not check['relative_volume_error'] <= spec['roundtrip_volume_rel_max']
                or not check.get('max_centroid_error_mm', math.inf) <= spec['roundtrip_position_mm_max']):
            failures.append('step_roundtrip')
        rows.append(dict(file=file.name, bom=bom, supports=supports, common_volume_mm3=overlaps,
                         roundtrip=check, failures=failures, sha256=digest(file.read_bytes())))
    report = dict(schema_version=1, spec=spec, cadquery=cq.__version__, ocp=version('cadquery-ocp'), layouts=rows,
                  source_sha256={p.name:digest(p.read_bytes().replace(b'\r\n', b'\n')) for p in
                                 (Path(__file__), Path(__file__).with_name('shaft.py'))},
                  input_manifests={name:digest((root/name/'manifest.json').read_bytes()) for name in inputs},
                  wall_s=time.perf_counter()-start,
                  limitations=['Static compound, nominal line-to-line shaft seats, mesh-only shaft loads.',
                               'No linkage, key, retainers, housing, bearing ratings, fatigue or fit verification.'])
    (out/'layout.json').write_bytes(canonical(report))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('root', 'request', 'out'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    report = build(args.root, json.loads(args.request.read_bytes()), args.out)
    for row in report['layouts']:
        print(row['file'], row['failures'], row['roundtrip'])
