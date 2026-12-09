
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_front_sleeve.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_front_sleeve_report.json'))

MESH_NAME = "Model53_Mesh"
MATERIAL_NAME = "Model53_Left_Shoulder_Front_Sleeve_Fur"


def group_index(obj, name):
    group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    return group.index


def create_material(obj):
    mat = bpy.data.materials.get(MATERIAL_NAME)
    if mat is None:
        mat = bpy.data.materials.new(MATERIAL_NAME)
    mat.diffuse_color = (0.42, 0.35, 0.30, 1.0)
    mat.use_nodes = True
    mat.use_backface_culling = False
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.42, 0.35, 0.30, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.94
        bsdf.inputs["Alpha"].default_value = 1.0
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def assign_weights(vert, deform, groups, t, height_t):
    weights = vert[deform]
    weights.clear()
    shoulder = 0.42 * (1.0 - t) + 0.14
    upper = 0.08 + 0.82 * t
    spine3 = 0.34 * (1.0 - t) * (0.86 + 0.14 * height_t)
    spine2 = 0.16 * (1.0 - t) * (1.0 - 0.3 * height_t)
    total = shoulder + upper + spine3 + spine2
    weights[groups["spine.002"]] = spine2 / total
    weights[groups["spine.003"]] = spine3 / total
    weights[groups["shoulder.L"]] = shoulder / total
    weights[groups["upper_arm.L"]] = upper / total


def nearest_vertex(bm, target, x_range, max_distance):
    best = None
    best_distance = max_distance
    for vert in bm.verts:
        if not x_range[0] <= vert.co.x <= x_range[1]:
            continue
        if not 0.535 <= vert.co.y <= 0.765 or not 0.07 <= vert.co.z <= 0.245:
            continue
        distance = (vert.co - target).length
        if distance < best_distance:
            best = vert
            best_distance = distance
    return best


def add_front_sleeve(obj, bm, deform, material_index):
    groups = {name: group_index(obj, name) for name in ("spine.002", "spine.003", "shoulder.L", "upper_arm.L")}
    rows = [
        {"body": Vector((-0.071, 0.552, 0.132)), "arm": Vector((-0.164, 0.555, 0.112))},
        {"body": Vector((-0.071, 0.580, 0.152)), "arm": Vector((-0.164, 0.583, 0.132))},
        {"body": Vector((-0.071, 0.610, 0.170)), "arm": Vector((-0.160, 0.613, 0.148))},
        {"body": Vector((-0.071, 0.642, 0.184)), "arm": Vector((-0.156, 0.645, 0.162))},
        {"body": Vector((-0.071, 0.674, 0.190)), "arm": Vector((-0.152, 0.678, 0.168))},
        {"body": Vector((-0.071, 0.706, 0.184)), "arm": Vector((-0.149, 0.711, 0.158))},
        {"body": Vector((-0.071, 0.736, 0.162)), "arm": Vector((-0.144, 0.742, 0.136))},
    ]
    columns = 9
    grid = []
    created = 0
    reused = 0
    for row_index, row in enumerate(rows):
        height_t = row_index / (len(rows) - 1)
        row_verts = []
        for col in range(columns):
            t = col / (columns - 1)
            eased = t * t * (3.0 - 2.0 * t)
            target = row["body"].lerp(row["arm"], eased)
            target.y = row["body"].y * (1 - t) + row["arm"].y * t
            target.z += 0.006 * (1.0 - abs(0.5 - t) * 2.0)
            if col == 0:
                vert = nearest_vertex(bm, target, (-0.083, -0.052), 0.024)
            elif col == columns - 1:
                vert = nearest_vertex(bm, target, (-0.184, -0.132), 0.030)
            else:
                vert = None
            if vert is None:
                vert = bm.verts.new(target)
                created += 1
            else:
                reused += 1
            assign_weights(vert, deform, groups, t, height_t)
            row_verts.append(vert)
        grid.append(row_verts)

    faces = []
    for row in range(len(grid) - 1):
        for col in range(columns - 1):
            try:
                face = bm.faces.new((grid[row][col], grid[row + 1][col], grid[row + 1][col + 1], grid[row][col + 1]))
            except ValueError:
                continue
            face.material_index = material_index
            face.smooth = True
            faces.append(face)
    return {"created_vertices": created, "reused_boundary_vertices": reused, "created_faces": len(faces)}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    material_index = create_material(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    old_material_indices = {
        index
        for index, material in enumerate(obj.data.materials)
        if material and material.name.startswith(MATERIAL_NAME)
    }
    old_faces = [face for face in bm.faces if face.material_index in old_material_indices]
    if old_faces:
        bmesh.ops.delete(bm, geom=old_faces, context="FACES")
        bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
    sleeve = add_front_sleeve(obj, bm, deform, material_index)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "sleeve": sleeve,
        "deleted_previous_sleeve_faces": len(old_faces),
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "note": "Added a forward-facing weighted shoulder sleeve over the left arm gap so the arm visually starts at the red-line pivot instead of behind the torn socket.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
