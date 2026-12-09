"""Asset-free, closed surface-of-revolution demo for Blender 5.1."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Vector

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from blender_workshop.paths import workspace_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segments", type=int, default=128)
    parser.add_argument("--resolution", type=int, default=640)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--no-render", action="store_true")
    opts = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if opts.segments < 8 or opts.resolution < 64 or opts.samples < 1:
        raise ValueError("Use segments >= 8, resolution >= 64, samples >= 1")
    profile = json.loads((REPO / "examples/lathe-profile.json").read_text())["height_radius"]
    output = Path(workspace_path("demos/lathe"))
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vertices, faces = [], []
    rings = profile[1:-1]
    for height, radius in rings:
        for j in range(opts.segments):
            angle = math.tau * j / opts.segments
            vertices.append((radius * math.cos(angle), radius * math.sin(angle), height))
    for i in range(len(rings) - 1):
        for j in range(opts.segments):
            a, b = i * opts.segments + j, i * opts.segments + (j + 1) % opts.segments
            faces.append((a, b, b + opts.segments, a + opts.segments))
    bottom, top = len(vertices), len(vertices) + 1
    vertices.extend([(0, 0, profile[0][0]), (0, 0, profile[-1][0])])
    for j in range(opts.segments):
        faces.append((bottom, (j + 1) % opts.segments, j))
        start = (len(rings) - 1) * opts.segments
        faces.append((start + j, start + (j + 1) % opts.segments, top))
    mesh = bpy.data.meshes.new("Closed lathe mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("Synthetic continuous profile", mesh)
    bpy.context.collection.objects.link(obj)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    metal = bpy.data.materials.new("Satin bronze")
    metal.use_nodes = True
    bsdf = metal.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.21, 0.105, 0.047, 1)
    bsdf.inputs["Metallic"].default_value = 0.78
    bsdf.inputs["Roughness"].default_value = 0.28
    obj.data.materials.append(metal)

    bpy.ops.mesh.primitive_plane_add(size=200)
    floor = bpy.context.object
    floor.name = "Studio floor"
    matte = bpy.data.materials.new("Studio grey")
    matte.diffuse_color = (0.16, 0.18, 0.19, 1)
    floor.data.materials.append(matte)

    bpy.ops.object.camera_add(location=(4.8, -7.0, 4.0))
    camera = bpy.context.object
    camera.rotation_euler = (Vector((0, 0, 1.25)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 4.2
    bpy.context.scene.camera = camera
    for name, location, energy, size in [
        ("Key", (3, -4, 6), 700, 4),
        ("Fill", (-4, -1, 3), 450, 3),
        ("Rim", (1, 4, 5), 900, 3),
    ]:
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size = energy, "DISK", size
        light = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(light)
        light.location = location
        light.rotation_euler = (Vector((0, 0, 1.3)) - light.location).to_track_quat("-Z", "Y").to_euler()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = opts.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = opts.resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(output / "preview.png")
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Studio world")
    scene.world.color = (0.22, 0.22, 0.22)
    scene.view_settings.view_transform = "AgX"

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bad_edges = sum(not edge.is_manifold for edge in bm.edges)
    bm.free()
    radial_error = max(abs(math.hypot(mesh.vertices[i * opts.segments + j].co.x,
                                      mesh.vertices[i * opts.segments + j].co.y) - radius)
                       for i, (_, radius) in enumerate(rings) for j in range(opts.segments))
    report = {"blender_version": bpy.app.version_string, "vertices": len(vertices),
              "faces": len(faces), "nonmanifold_edges": bad_edges,
              "max_radial_error": radial_error, "synthetic_profile": True}
    if bad_edges or radial_error > 1e-6:
        raise AssertionError(report)
    (output / "geometry-report.json").write_text(json.dumps(report, indent=2) + "\n")
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "lathe.blend"))
    if not opts.no_render:
        bpy.ops.render.render(write_still=True)
    print("WORKSHOP_DEMO_OK " + json.dumps(report))


if __name__ == "__main__":
    main()
