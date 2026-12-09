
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


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_solid_socket_sleeve.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_solid_socket_sleeve_report.json'))
MESH_NAME = "Model53_Mesh"
REPLACE_GROUPS = {"spine", "spine.001", "spine.002", "spine.003", "shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}


def create_material(obj):
    name = "Model53_Left_Shoulder_Solid_Fur_Socket"
    mat = bpy.data.materials.get(name)
    if not mat:
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (0.64, 0.57, 0.49, 1.0)
        mat.use_nodes = True
        mat.use_backface_culling = False
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.64, 0.57, 0.49, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.88
            bsdf.inputs["Alpha"].default_value = 1.0
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def ensure_group(obj, name):
    group = obj.vertex_groups.get(name)
    if not group:
        group = obj.vertex_groups.new(name=name)
    return group.index


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def smoothstep(edge0, edge1, value):
    if edge0 == edge1:
        return 0.0
    t = max(0.0, min(1.0, (value - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def assign_weights(obj, deform, vert):
    replace = group_indices(obj, REPLACE_GROUPS)
    weights = vert[deform]
    for index in list(replace):
        if index in weights:
            del weights[index]
    spine2 = ensure_group(obj, "spine.002")
    spine3 = ensure_group(obj, "spine.003")
    shoulder = ensure_group(obj, "shoulder.L")
    upper = ensure_group(obj, "upper_arm.L")
    arm_t = smoothstep(-0.075, -0.185, vert.co.x)
    high = smoothstep(0.56, 0.75, vert.co.y)
    upper_w = 0.10 + 0.66 * arm_t
    shoulder_w = 0.42 - 0.10 * arm_t + 0.08 * high
    spine3_w = 0.34 * (1.0 - arm_t)
    spine2_w = max(0.02, 0.10 * (1.0 - arm_t))
    total = upper_w + shoulder_w + spine3_w + spine2_w
    weights[spine2] = spine2_w / total
    weights[spine3] = spine3_w / total
    weights[shoulder] = shoulder_w / total
    weights[upper] = upper_w / total


def add_socket(obj, material_index):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    deform = bm.verts.layers.deform.verify()

    rows = 9
    cols = 9
    grid = []
    for row in range(rows):
        v = row / (rows - 1)
        y = 0.552 + 0.208 * v
        # Body edge stays near the red shoulder/root line. Arm edge reaches the
        # mirrored upper arm shell so the visible gap is covered from the top.
        body_x = -0.060 - 0.014 * v
        arm_x = -0.145 - 0.040 * (1.0 - abs(v - 0.52) * 2.0)
        body_z = 0.126 + 0.046 * v
        arm_z = 0.086 + 0.060 * v
        row_verts = []
        for col in range(cols):
            u = col / (cols - 1)
            eased = u * u * (3.0 - 2.0 * u)
            x = body_x * (1.0 - eased) + arm_x * eased
            z = body_z * (1.0 - eased) + arm_z * eased
            z += 0.020 * (1.0 - abs(u - 0.48) * 2.0)
            vert = bm.verts.new((x, y, z))
            assign_weights(obj, deform, vert)
            row_verts.append(vert)
        grid.append(row_verts)

    faces = []
    for row in range(rows - 1):
        for col in range(cols - 1):
            face = bm.faces.new((grid[row][col], grid[row + 1][col], grid[row + 1][col + 1], grid[row][col + 1]))
            face.material_index = material_index
            face.smooth = True
            faces.append(face)

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {"created_vertices": rows * cols, "created_faces": len(faces), "rows": rows, "cols": cols}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    material_index = create_material(obj)
    socket = add_socket(obj, material_index)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "material_index": material_index,
        "socket": socket,
        "note": "Added a wider opaque skinned shoulder socket sleeve from the red shoulder root to the mirrored left upper arm. This is intended to cover the visible broken-arm gap without shortening the arm.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
