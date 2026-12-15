"""Coaxial spindle and sleeve materialization for grounded typed rotary bodies."""
import json
import math


ROTARY_KINDS = {'motor', 'gear_stage'}
_PROFILE_FIELDS = {'journal_radius_m', 'journal_length_m', 'sleeve_length_m',
                   'sleeve_outer_radius_m', 'radial_gap_m', 'min_radial_gap_m', 'sleeve_material'}
_READBACK_M = 1e-8
LIMITATIONS = [
    'Homogeneous axisymmetric spindle and two identical nominal plain sleeves in a local frame.',
    'Ideal planar radial force is split statically between symmetric support stations.',
    'Sleeve compliance, operating contact, alignment errors, retention, mounts and service life remain open.',
]


def validate_profile(profile):
    from .ir import _num, material_record

    if not isinstance(profile, dict) or profile.keys() != _PROFILE_FIELDS:
        raise ValueError('Expected journal, sleeve, radial fit and sleeve material fields')
    for key in _PROFILE_FIELDS - {'sleeve_material'}:
        _num(profile[key], positive=True)
    material_record(profile['sleeve_material'])
    if (profile['sleeve_outer_radius_m'] <= profile['journal_radius_m'] + profile['radial_gap_m']
            or profile['sleeve_length_m'] >= profile['journal_length_m']):
        raise ValueError('Sleeves need positive wall thickness and axial margin inside the journals')


def validate_profiles(profiles):
    if not isinstance(profiles, dict) or not profiles or not profiles.keys() <= ROTARY_KINDS:
        raise ValueError('Declare spindle profiles for one or both typed rotary component kinds')
    for profile in profiles.values():
        validate_profile(profile)


def spindle_properties(radius, thickness, profile, density):
    journal = profile['journal_radius_m']
    if journal >= radius:
        raise ValueError('Journal radius must be below its spindle shoulder radius')
    disk_volume = math.pi * radius**2 * thickness
    journals_volume = 2 * math.pi * journal**2 * profile['journal_length_m']
    return (density*(disk_volume+journals_volume),
            density*(disk_volume*radius**2+journals_volume*journal**2)/2)


def spindle_shape(radius, thickness, profile, density):
    import cadquery as cq
    from .compiler import part

    _, disk = part('rotor', radius, 0., 0., thickness, 0., density)
    journal_radius = 1000*profile['journal_radius_m']
    length = 1000*profile['journal_length_m']
    axle = cq.Solid.makeCylinder(journal_radius, 1000*thickness+2*length,
                                cq.Vector(0., 0., -500*thickness-length))
    solid = disk.fuse(axle).clean()
    if not solid.isValid() or len(solid.Solids()) != 1:
        raise RuntimeError('Spindle union must create one valid solid')
    volume = solid.Volume()
    return {'mass_kg': volume*density*1e-9, 'volume_mm3': volume,
            'inertia_kg_m2': solid.matrixOfInertia(solid)[2][2]*density*1e-15}, solid


def _cylinders(solid):
    records = []
    for face in solid.Faces():
        if face.geomType() == 'CYLINDER':
            cylinder = face._geomAdaptor().Cylinder()
            axis = cylinder.Axis()
            if (math.hypot(axis.Location().X(), axis.Location().Y()) > 1000*_READBACK_M
                    or abs(abs(axis.Direction().Z())-1) > 1e-10):
                raise RuntimeError('Cylindrical STEP surface is off the spindle axis')
            extent = face.BoundingBox()
            records.append((cylinder.Radius()/1000, extent.zmin/1000, extent.zmax/1000))
    return records


def _reactions(cases, body, joint_index, centers, limits):
    reports = []
    for case in cases:
        samples = []
        for sample in case['samples']:
            action, = [a for a in sample['bodies'][body]['actions'] if a['source'] == f'joint:{joint_index}']
            if abs(action['couple_nm']) > limits['moment_nm']:
                raise ValueError('Sleeve load split requires a pure radial joint reaction')
            fx, fy = action['force_n']
            samples.append({'input_angle_rad': sample['input_angle_rad'],
                            'forces_on_sleeves_n': [[-fx/2, -fy/2, 0.] for _ in centers]})
        reports.append({'source': case['source'], 'samples': samples,
                        'peak_radial_force_per_sleeve_n': max(math.hypot(*s['forces_on_sleeves_n'][0])
                                                            for s in samples)})
    return reports


def _one(out, folder, component, body, joint_index, profile, props, cases, limits):
    import cadquery as cq
    from .compiler import _check_solid
    from .run import digest

    source = out / props['step']
    placed = cq.importers.importStep(str(source)).val()
    center = placed.Center()
    spindle = placed.translate((-center.x, -center.y, -center.z))
    shaft_faces = sorted(_cylinders(spindle), key=lambda row: row[1])
    if len(shaft_faces) != 3:
        raise RuntimeError('Expected two journals and one spindle shoulder from STEP')
    journals = shaft_faces[0], shaft_faces[-1]
    sleeve_density = profile['sleeve_material']['density_kg_m3']
    bore = profile['journal_radius_m']+profile['radial_gap_m']
    wall = profile['sleeve_outer_radius_m']
    sleeve_length = profile['sleeve_length_m']
    folder.mkdir()
    spindle_path = folder / 'spindle.step'
    cq.exporters.export(spindle, str(spindle_path))
    sleeve_parts, sleeves, centers = [], [], []
    for index, (_, z_min, z_max) in enumerate(journals, start=1):
        z = (z_min+z_max)/2
        centers.append(z)
        shape = (cq.Workplane('XY').circle(1000*wall).circle(1000*bore).extrude(1000*sleeve_length).val()
                 .translate((0., 0., 1000*(z-sleeve_length/2))))
        volume = shape.Volume()
        measured = {'volume_mm3': volume, 'mass_kg': volume*sleeve_density*1e-9,
                    'inertia_kg_m2': shape.matrixOfInertia(shape)[2][2]*sleeve_density*1e-15}
        path = folder / f'sleeve-{index}.step'
        cq.exporters.export(shape, str(path))
        local = cq.importers.importStep(str(path)).val()
        _check_solid(local, shape, measured, path.name)
        sleeves.append(local)
        sleeve_parts.append({'id': f'{component["id"]}:sleeve:{index}', 'material': profile['sleeve_material'],
                             **measured, 'step': path.relative_to(out).as_posix()})
    path = folder / 'assembly.step'
    cq.exporters.export(cq.Compound.makeCompound([spindle, *sleeves]), str(path))
    assembly = cq.importers.importStep(str(path)).val()
    solids = sorted(assembly.Solids(), key=lambda solid: solid.Center().z)
    if not assembly.isValid() or len(solids) != 3:
        raise RuntimeError('Spindle support local assembly did not re-import as three solids')
    _check_solid(solids[1], spindle, props, component['id'])
    sleeve_faces = []
    for loaded, reference, measured in zip((solids[0], solids[2]), sleeves, sleeve_parts):
        _check_solid(loaded, reference, measured, measured['id'])
        surfaces = _cylinders(loaded)
        if len(surfaces) != 2:
            raise RuntimeError('Sleeve STEP must preserve its bore and outside diameter')
        sleeve_faces.append(min(surfaces))
    distances = [solids[1].distance(solid)/1000 for solid in (solids[0], solids[2])]
    radial = [b[0]-j[0] for b, j in zip(sleeve_faces, journals)]
    if any(abs(measured-expected) > _READBACK_M for measured, expected in zip(distances, radial)):
        raise RuntimeError('Measured STEP distance disagrees with the coaxial radial geometry')
    margin = min(min(b[1]-j[1], j[2]-b[2]) for b, j in zip(sleeve_faces, journals))
    gap = min(radial)-_READBACK_M
    failures = [key for key, passed in (('nominal_radial_fit', gap >= profile['min_radial_gap_m']),
                                         ('sleeve_axial_margin', margin > _READBACK_M)) if not passed]
    return {'body': component['id'], 'joint': joint_index, 'profile': profile,
            'status': 'failed' if failures else 'verified', 'failures': failures,
            'origin_world_m': [*body['pose'][:2], 0.], 'axis_world': [0., 0., 1.],
            'source_step': props['step'], 'source_step_sha256': digest(source.read_bytes()),
            'assembly_step': path.relative_to(out).as_posix(),
            'spindle_local_step': spindle_path.relative_to(out).as_posix(), 'sleeves': sleeve_parts,
            'journal_cylinders_m': journals, 'bore_cylinders_m': sleeve_faces, 'sleeve_centers_z_m': centers,
            'nominal_radial_gap_lower_bound_m': gap, 'cad_distances_m': distances,
            'nominal_sleeve_axial_margin_m': margin, 'readback_allowance_m': _READBACK_M,
            'reactions': _reactions(cases, component['id'], joint_index, centers, limits)}


def analyze(out, winner, profiles, load_path, limits):
    from .run import canonical, digest

    content = (out / load_path).read_bytes()
    cases = json.loads(content)['cases']
    if not cases or any(case['status'] != 'verified' or not case['samples'] for case in cases):
        raise ValueError('Expected verified rotary load cases with samples')
    graph = winner['mechanism']
    bodies = {row['id']: row for row in graph['bodies']}
    bom = {row['id']: row for row in json.loads((out / 'bom.json').read_bytes())}
    components = [row for row in winner['design']['components'] if row['kind'] in profiles]
    if {c['kind'] for c in components} != profiles.keys():
        raise ValueError('A declared rotary kind did not occur in the selected architecture')
    root = out / 'rotary-supports'
    root.mkdir()
    reports = []
    for index, component in enumerate(components, start=1):
        name = component['id']
        profile = profiles[component['kind']]
        if component.get('spindle') != profile:
            raise ValueError('Packaged spindle differs from the required rotary support')
        joints = [(i, j) for i, j in enumerate(graph['joints'])
                  if j['kind'] == 'revolute' and j['a'] == 'ground' and j['b'] == name]
        if len(joints) != 1 or joints[0][1]['anchor_b_m'] != [0., 0.]:
            raise ValueError('Rotary sleeves require a grounded revolute at the spindle center')
        reports.append(_one(out, root / f'support-{index:02d}', component, bodies[name],
                            joints[0][0], profile, bom[name], cases, limits))
    status = 'verified' if all(row['status'] == 'verified' for row in reports) else 'failed'
    path = root / 'result.json'
    path.write_bytes(canonical({'schema_version': 1, 'status': status, 'supports': reports,
                                'load_transfer': load_path, 'load_transfer_sha256': digest(content),
                                'limitations': LIMITATIONS}))
    return status, path.relative_to(out).as_posix()
