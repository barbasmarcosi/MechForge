"""E035 step 2 (Blender's bpy, -I): import the STL files, measure them, place the pair and render a PNG.
Usage: python -I blender_check.py export.out.json OUT.png > blender.out.json
Gate declared before running: no non-manifold edges, and mesh volume within 1e-3 relative of the
B-rep volume (the STL is a tessellation, so it cannot match exactly)."""
import json
import math
import sys


def main():
    import bpy
    import bmesh  # importable only after bpy
    spec = json.load(open(sys.argv[1])); png = sys.argv[2]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rows = []
    for g in spec['gears']:
        bpy.ops.wm.stl_import(filepath=g['stl'])
        ob = bpy.context.selected_objects[0]; ob.name = g['name']
        bm = bmesh.new(); bm.from_mesh(ob.data)
        nonmanifold = sum(1 for e in bm.edges if not e.is_manifold)
        vol = bm.calc_volume(signed=True); bm.free()
        rel = abs(vol - g['brep_volume_mm3']) / g['brep_volume_mm3']
        rows.append({'name': g['name'], 'triangles': len(ob.data.polygons), 'non_manifold_edges': nonmanifold,
                     'mesh_volume_mm3': vol, 'brep_volume_mm3': g['brep_volume_mm3'], 'rel_diff': rel,
                     'passed': nonmanifold == 0 and rel <= 1e-3})
        if g['name'] == 'driven':
            ob.location = (spec['center_distance_mm'], 0., 0.); ob.rotation_euler = (0., 0., spec['driven_phase_rad'])
    scene = bpy.context.scene
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam)
    cam.location = (spec['center_distance_mm'] / 2, -40., 35.); cam.rotation_euler = (math.radians(50), 0., 0.)
    scene.camera = cam
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(40), math.radians(20), 0.)
    # Workbench and EEVEE need an OpenGL/Vulkan context (libEGL), which this machine does not have;
    # Cycles on the CPU needs none.
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = 16
    world = bpy.data.worlds.new('w'); world.color = (0.8, 0.8, 0.8); scene.world = world
    sun.data.energy = 3.
    scene.render.resolution_x, scene.render.resolution_y = 800, 500
    scene.render.filepath = png
    bpy.ops.render.render(write_still=True)
    return json.dumps({'blender': bpy.app.version_string, 'render_engine': 'CYCLES (CPU, 16 samples)', 'png': png,
                       'gears': rows, 'all_passed': all(r['passed'] for r in rows)}, indent=1)


if __name__ == '__main__':
    t = main()
    sys.stdout.write(t + '\n')
