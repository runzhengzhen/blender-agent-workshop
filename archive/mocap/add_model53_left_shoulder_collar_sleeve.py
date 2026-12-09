
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import math
import shutil
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_collar_sleeve.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_collar_sleeve_report.json'))

MESH_NAME = "Model53_Mesh"
SOURCE_MATERIAL = "Material.001"
COLLAR_GROUP = "Model53_Left_Shoulder_Collar_Sleeve"


def group_index(obj, name):
    group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    return group.index


def material_index(obj, name):
    for index, material in enumerate(obj.data.materials):
        if material and material.name == name:
            return index
    raise RuntimeError(f"Missing material: {name}")


def build_uv_sampler(mesh, source_material_index, uv_layer):
    samples = []
    for poly in mesh.polygons:
        if poly.material_index != source_material_index:
            continue
        center = poly.center
        if not (-0.24 <= center.x <= -0.045 and 0.52 <= center.y <= 0.78 and -0.02 <= center.z <= 0.26):
            continue
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            samples.append((co.copy(), uv_layer.data[loop_index].uv.copy()))
    kd = KDTree(len(samples))
    for index, (co, _uv) in enumerate(samples):
        kd.insert(co, index)
    kd.balance()
    return samples, kd


def apply_loop_uvs(mesh, face_indices, samples, kd, uv_layer):
    max_distance = 0.0
    patched_loops = 0
    for poly_index in face_indices:
        poly = mesh.polygons[poly_index]
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            _co, sample_index, distance = kd.find(co)
            uv_layer.data[loop_index].uv = samples[sample_index][1]
            max_distance = max(max_distance, distance)
            patched_loops += 1
    return {"patched_loops": patched_loops, "max_uv_sample_distance": round(max_distance, 6)}


def assign_weights(vert, deform, groups, across_t, angle):
    weights = vert[deform]
    weights.clear()
    upper = 0.10 + 0.78 * across_t
    shoulder = 0.36 * (1.0 - across_t) + 0.16
    spine3 = 0.32 * (1.0 - across_t)
    spine2 = 0.12 * (1.0 - across_t)
    # Lower part of the sleeve can follow the upper arm a bit more, avoiding a
    # rigid fan when the arm lifts from the red-line pivot.
    if math.sin(angle) < -0.3:
        upper += 0.08
        spine2 *= 0.75
        spine3 *= 0.85
    total = upper + shoulder + spine3 + spine2
    weights[groups["upper_arm.L"]] = upper / total
    weights[groups["shoulder.L"]] = shoulder / total
    weights[groups["spine.003"]] = spine3 / total
    weights[groups["spine.002"]] = spine2 / total


def remove_prior_collar(obj, bm, deform):
    collar_index = obj.vertex_groups.get(COLLAR_GROUP)
    if collar_index is None:
        return 0
    selected = []
    for face in bm.faces:
        hits = 0
        for vert in face.verts:
            if vert[deform].get(collar_index.index, 0.0) > 0.5:
                hits += 1
        if hits >= 2:
            selected.append(face)
    if selected:
        bmesh.ops.delete(bm, geom=selected, context="FACES")
        bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
    return len(selected)


def add_collar(obj, bm, deform, material_index_value):
    groups = {name: group_index(obj, name) for name in ("spine.002", "spine.003", "shoulder.L", "upper_arm.L")}
    collar_group = group_index(obj, COLLAR_GROUP)
    rings = 6
    segments = 18
    grid = []
    created_vertices = 0

    for ring in range(rings):
        t = ring / (rings - 1)
        ease = t * t * (3.0 - 2.0 * t)
        center = Vector((-0.073, 0.642, 0.134)).lerp(Vector((-0.162, 0.636, 0.103)), ease)
        radius_y = 0.126 * (1.0 - t) + 0.096 * t
        radius_z = 0.053 * (1.0 - t) + 0.040 * t
        ring_verts = []
        for seg in range(segments):
            angle = 2.0 * math.pi * seg / segments
            # Keep the body-facing seam flatter so it reads as shoulder fur, not
            # a perfect artificial tube.
            y = center.y + math.sin(angle) * radius_y
            z = center.z + math.cos(angle) * radius_z
            x = center.x + 0.006 * math.cos(angle) * (1.0 - t) - 0.003 * math.sin(angle) * t
            vert = bm.verts.new((x, y, z))
            vert[deform][collar_group] = 1.0
            assign_weights(vert, deform, groups, t, angle)
            ring_verts.append(vert)
            created_vertices += 1
        grid.append(ring_verts)

    faces = []
    for ring in range(rings - 1):
        for seg in range(segments):
            next_seg = (seg + 1) % segments
            try:
                face = bm.faces.new((grid[ring][seg], grid[ring + 1][seg], grid[ring + 1][next_seg], grid[ring][next_seg]))
            except ValueError:
                continue
            face.material_index = material_index_value
            face.smooth = True
            faces.append(face)
    # Partial caps on top/front so the most visible hole near the red line is
    # closed, while the back side stays open and does not bulge through the arm.
    for ring_index in (0, rings - 1):
        center_vert = bm.verts.new(sum((v.co for v in grid[ring_index]), Vector()) / segments)
        center_vert[deform][collar_group] = 1.0
        assign_weights(center_vert, deform, groups, ring_index / (rings - 1), 0.0)
        for seg in range(segments):
            angle = 2.0 * math.pi * seg / segments
            if math.cos(angle) < -0.35:
                continue
            next_seg = (seg + 1) % segments
            verts = (center_vert, grid[ring_index][seg], grid[ring_index][next_seg])
            if ring_index == rings - 1:
                verts = (center_vert, grid[ring_index][next_seg], grid[ring_index][seg])
            try:
                face = bm.faces.new(verts)
            except ValueError:
                continue
            face.material_index = material_index_value
            face.smooth = True
            faces.append(face)

    return {"created_vertices": created_vertices, "created_faces": len(faces)}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    source_material_index = material_index(obj, SOURCE_MATERIAL)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    removed_prior = remove_prior_collar(obj, bm, deform)
    collar = add_collar(obj, bm, deform, source_material_index)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    uv_layer = obj.data.uv_layers.active
    samples, kd = build_uv_sampler(obj.data, source_material_index, uv_layer)
    new_face_start = max(0, len(obj.data.polygons) - collar["created_faces"])
    uv_report = apply_loop_uvs(obj.data, range(new_face_start, len(obj.data.polygons)), samples, kd, uv_layer)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "removed_prior_collar_faces": removed_prior,
        "collar": collar,
        "uv": uv_report,
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "note": "Added a weighted oval collar sleeve that wraps the left shoulder gap instead of using a flat patch.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
