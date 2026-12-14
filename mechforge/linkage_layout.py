"""Axial placement of a compiled linkage beside a verified stage. CAD profile only.

The compiled linkage (E010, E043) is a coplanar ideal model: crank, rod and slider share one
plane. The stage (E028) puts its gears in another. Mounting the linkage on one of the stage
shafts therefore needs a declared axial stack, and that stack has to fit between the gear face
and the bearing inner face the stage run already fixed.

This module checks one or more declared stacks against the stage geometry: the free span left
by the gear and the two bearings, the axial extent of the plates, and - with CadQuery - the
common volume and the exact minimum distance between the moving plates, between the plates
themselves and against the gear solids, at sampled crank angles.
"""
import argparse
import json
import math
from itertools import combinations
from pathlib import Path
import time
from importlib.metadata import version

from .compiler import compile_chain
from .planar import Mechanism
from .run import canonical, digest, verify


def bands(span, offset, gear_width, bearing_width):
    """Axial intervals (name, z_low, z_high) that the linkage must avoid on its shaft.

    Convention shared with E053: gear midplane at z = 0, bearings centred on the support
    stations span/2 either side of the bearing offset. Shafts are not listed because the
    linkage is mounted on one, not clear of it.
    """
    half = bearing_width / 2
    return [('gear', -gear_width / 2, gear_width / 2),
            ('lower_bearing', offset - span / 2 - half, offset - span / 2 + half),
            ('upper_bearing', offset + span / 2 - half, offset + span / 2 + half)]


def envelope(rows, clearance, low_limit, high_limit):
    """Free axial spans on the shaft, kept `clearance` away from every occupied interval."""
    blocked = sorted((low, high) for _, low, high in rows)
    free, cursor = [], low_limit
    for low, high in blocked:
        if low > cursor:
            free.append((cursor, low))
        cursor = max(cursor, high)
    if high_limit > cursor:
        free.append((cursor, high_limit))
    return [(low + clearance, high - clearance) for low, high in free if high - low > 2 * clearance]


def stack(planes, thickness):
    """Axial interval of each body ordered along z, the stack extent, and any axial overlap."""
    items = sorted(((name, z, z + thickness[name]) for name, z in planes.items()), key=lambda row: row[1])
    overlaps = [a + '/' + b for (a, _, ahigh), (b, blow, _) in zip(items, items[1:]) if blow < ahigh]
    return items, items[0][1], items[-1][2], overlaps


def inside(items, spans):
    """Whether the whole stack sits inside one free span."""
    return any(low <= items[0][1] and items[-1][2] <= high for low, high in spans)


def poses(graph, samples):
    """Solved body poses (x, y, angle) at `samples` crank angles."""
    mechanism = Mechanism(graph)
    state = mechanism.initial.copy()
    rows = []
    for index in range(samples):
        state, error, condition = mechanism.position(2 * math.pi * index / samples, state)
        if not error < 1e-10 or not condition < 1e12:
            raise ValueError('Pose solve failed')
        rows.append({name: [float(state[mechanism.index[name]]), float(state[mechanism.index[name] + 1]),
                             float(state[mechanism.index[name] + 2])] for name in mechanism.ids})
    return rows


def build(root, spec, out):
    import cadquery as cq
    start = time.perf_counter()
    if spec['schema_version'] != 1 or type(spec['samples']) is not int or not 1 <= spec['samples'] <= 720:
        raise ValueError('Expected layout v1 with 1..720 samples')
    if type(spec['exact_samples']) is not int or not 1 <= spec['exact_samples'] <= spec['samples']:
        raise ValueError('Expected 1..samples exact samples')
    for key in ('common_volume_mm3_max', 'min_clearance_m', 'span_m', 'bearing_offset_m', 'shaft_extension_m'):
        if type(spec[key]) not in (float, int) or not math.isfinite(spec[key]) or spec[key] < 0:
            raise ValueError('Invalid ' + key)
    inputs = {}
    for folder in ('1_stage', '2_gears', '3_hardware'):
        if not verify(root / folder)['valid']:
            raise ValueError('Incomplete source ' + folder)
        inputs[folder] = json.loads((root / folder / 'result.json').read_bytes())
    stage, gears, hardware = inputs.values()
    if not stage['winner'] or any(r['summary']['status'] != 'checks_passed' for r in (gears, hardware)):
        raise ValueError('Source screen failed')
    bearer, = [c for c in hardware['components'] if c['kind'] == 'bearing']
    gear_spec = json.loads((root / '2_gears/request.json').read_bytes())['spec']
    if gear_spec['bore_m'] != stage['winner']['bore_m'] or bearer['bearing_solids'] != 'separate':
        raise ValueError('Mismatched source geometry')
    graph, _, shapes = compile_chain(spec['radius_m'], spec['rod_m'], spec['ratios'], spec['geometry'])
    # Stage rotors are the E028 gears already in the assembly; only the moving linkage is stacked.
    linkage = [b['id'] for b in graph['bodies'] if not b['id'].startswith('drive_')]

    def centred(shape):
        box = shape.BoundingBox()
        return shape.translate((0., 0., -(box.zmin + box.zmax) / 2))

    shapes = {name: centred(shapes[name]) for name in shapes}
    thickness = {name: shapes[name].BoundingBox().zlen / 1000 for name in linkage}
    rows = bands(spec['span_m'], spec['bearing_offset_m'], gear_spec['width_m'], bearer['dimensions']['width_B_m'])
    reach = spec['span_m'] / 2 + bearer['dimensions']['width_B_m'] / 2 + spec['shaft_extension_m']
    gaps = envelope(rows, spec['min_clearance_m'], spec['bearing_offset_m'] - reach, spec['bearing_offset_m'] + reach)
    distance = gears['mesh']['nominal_center_distance_m']
    phase = math.degrees(gears['mesh']['driven_phase_rad'])
    offset = 0. if spec['side'] == 'driver' else distance
    if spec['side'] not in ('driver', 'driven'):
        raise ValueError('Expected driver or driven side')
    wheels = [centred(cq.importers.importStep(str((root / '2_gears' / g['step']['path']).resolve())).val()).rotate(
        (0, 0, 0), (0, 0, 1), shift * phase) for shift, g in enumerate(gears['gears'])]
    solved = poses(graph, spec['samples'])
    gear_band = rows[0][1], rows[0][2]
    out.mkdir(parents=True, exist_ok=False)
    reports = []
    for declared in spec['layouts']:
        planes = declared['planes_m']
        if set(planes) != set(linkage):
            raise ValueError('Layout must name exactly ' + ', '.join(sorted(linkage)))
        items, low, high, overlaps = stack(planes, thickness)
        failures = set('axial_overlap:' + pair for pair in overlaps)
        if not inside(items, gaps):
            failures.add('stack_outside_free_span')
        # z intervals are pose-independent: a plate rotates about z inside its band. A pair
        # separated along z therefore has distance >= that separation, without any CAD call;
        # only pairs sharing a band need exact solids at the declared exact samples.
        band = {name: (plane, plane + thickness[name]) for name, plane in planes.items()}
        band['driver_gear'] = band['driven_gear'] = gear_band
        pairs = []
        for a, b in combinations(band, 2):
            pair = '/'.join(sorted((a, b)))
            separation = max(band[a][0] - band[b][1], band[b][0] - band[a][1])
            pairs.append((a, b, pair, max(separation, 0.)))
        exact = [(a, b, pair, gap) for a, b, pair, gap in pairs if gap == 0.]
        closest = {'distance_m': math.inf, 'pose': None, 'pair': None, 'kind': None}
        common = 0.
        assembled = {}
        exact_poses = list(range(0, spec['samples'], max(1, spec['samples'] // spec['exact_samples'])))
        for index, pose in enumerate(solved):
            bodies = {}
            for name, plane in planes.items():
                x, y, angle = pose[name]
                bodies[name] = shapes[name].rotate((0, 0, 0), (0, 0, 1), math.degrees(angle)).translate(
                    (1000 * (x + offset), 1000 * y, 1000 * (plane + thickness[name] / 2)))
            for shift, wheel in enumerate(wheels):
                bodies[('driver_gear', 'driven_gear')[shift]] = wheel.translate((1000 * shift * distance, 0., 0.))
            if index == 0:
                assembled = bodies
            if exact and index not in exact_poses:
                continue
            for a, b, pair, _ in exact:
                left, right = bodies[a], bodies[b]
                if pair == 'driven_gear/driver_gear' and index > 0:
                    continue  # static relative pose: the mesh was checked once at pose 0
                volume = left.intersect(right).Volume()
                if not math.isfinite(volume) or volume < 0:
                    raise ValueError('Invalid common volume')
                common = max(common, volume)
                if volume > spec['common_volume_mm3_max']:
                    failures.add('interference:' + pair)
                if pair == 'driven_gear/driver_gear':
                    continue  # intended tooth mesh, not a clearance pair
                gap = 0. if volume else left.distance(right) * 1e-3
                if gap < closest['distance_m']:
                    closest = {'distance_m': gap, 'pose': index, 'pair': pair, 'kind': 'exact'}
        # Axial separation is a pose-independent lower bound on the 3D distance.
        for a, b, pair, gap in pairs:
            if gap and gap < closest['distance_m']:
                closest = {'distance_m': gap, 'pose': None, 'pair': pair, 'kind': 'axial_lower_bound'}
        if closest['distance_m'] < spec['min_clearance_m']:
            failures.add('clearance_below_minimum')
        file = out / (declared['id'] + '.step')
        compound = cq.Compound.makeCompound([s for shape in assembled.values() for s in shape.Solids()])
        cq.exporters.export(compound, str(file))
        reports.append(dict(id=declared['id'], planes_m=planes,
                            stack=[dict(body=a, z_low_m=b, z_high_m=c) for a, b, c in items],
                            stack_extent_m=[low, high], free_spans_m=gaps, inside_free_span=inside(items, gaps),
                            closest=closest, max_common_volume_mm3=common, failures=sorted(failures), file=file.name,
                            sha256=digest(file.read_bytes())))
    report = dict(schema_version=1, spec=spec, cadquery=cq.__version__, ocp=version('cadquery-ocp'),
                  obstacles=[dict(part=a, z_low_m=b, z_high_m=c) for a, b, c in rows], layouts=reports,
                  source_sha256={p.name: digest(p.read_bytes().replace(b'\r\n', b'\n')) for p in
                                 (Path(__file__), Path(__file__).with_name('compiler.py'), Path(__file__).with_name('planar.py'))},
                  input_manifests={name: digest((root / name / 'manifest.json').read_bytes()) for name in inputs},
                  wall_s=time.perf_counter() - start,
                  limitations=['One declared stack per layout, checked with exact solids where bands share z; the axial lower bound covers the whole cycle for separated pairs because plates rotate about z inside their bands.',
                               'No pin, key or guide hardware; the plates are the compiler CAD mass proxies and the slider has no guide.'])
    (out / 'layout.json').write_bytes(canonical(report))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('root', 'request', 'out'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    result = build(args.root, json.loads(args.request.read_bytes()), args.out)
    for entry in result['layouts']:
        print(entry['id'], entry['failures'], entry['closest'])
