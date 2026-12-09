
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_shoulder_bridge.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_shoulder_bridge_report.json'))

MESH_NAME = "Model53_Mesh"


def group_index(obj, name):
    group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    return group.index


def create_bridge_material(obj):
    existing = bpy.data.materials.get("Model53_Left_Shoulder_Stitch_Fur")
    if existing:
        obj.data.materials.append(existing)
        return len(obj.data.materials) - 1

    mat = bpy.data.materials.new("Model53_Left_Shoulder_Stitch_Fur")
    mat.diffuse_color = (0.62, 0.54, 0.46, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.62, 0.54, 0.46, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9
        bsdf.inputs["Alpha"].default_value = 1.0
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def blend(a, b, t):
    return a * (1.0 - t) + b * t


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    material_index = create_bridge_material(obj)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()

    spine2 = group_index(obj, "spine.002")
    spine3 = group_index(obj, "spine.003")
    shoulder = group_index(obj, "shoulder.L")
    upper = group_index(obj, "upper_arm.L")

    # Columns go from the body-side shoulder line (red mark) to the upper-arm
    # root (yellow gap). Rows run from lower armpit to upper shoulder. The
    # surface is slightly convex in z so it reads as a socket instead of a flat
    # pasted triangle.
    rows = [
        {"body": (-0.073, 0.565, 0.121), "arm": (-0.132, 0.565, 0.116)},
        {"body": (-0.071, 0.605, 0.137), "arm": (-0.143, 0.602, 0.124)},
        {"body": (-0.070, 0.645, 0.151), "arm": (-0.150, 0.644, 0.132)},
        {"body": (-0.069, 0.687, 0.156), "arm": (-0.151, 0.690, 0.130)},
        {"body": (-0.068, 0.728, 0.148), "arm": (-0.142, 0.734, 0.118)},
    ]
    columns = 5
    verts = []
    for row_index, row in enumerate(rows):
        body = row["body"]
        arm = row["arm"]
        row_verts = []
        for col in range(columns):
            t = col / (columns - 1)
            # Ease toward the arm side so the body-side seam stays tight at the
            # red pivot line while the outer side has room to fold with the arm.
            eased = t * t * (3.0 - 2.0 * t)
            x = blend(body[0], arm[0], eased)
            y = blend(body[1], arm[1], t)
            z = blend(body[2], arm[2], eased) + 0.008 * (1.0 - abs(0.5 - t) * 2.0)
            vert = bm.verts.new((x, y, z))
            weights = vert[deform]
            shoulder_w = 0.32 + 0.16 * (1.0 - t)
            upper_w = 0.08 + 0.62 * t
            spine3_w = 0.40 * (1.0 - t)
            spine2_w = 0.10 * (1.0 - t)
            total = shoulder_w + upper_w + spine3_w + spine2_w
            weights[spine2] = spine2_w / total
            weights[spine3] = spine3_w / total
            weights[shoulder] = shoulder_w / total
            weights[upper] = upper_w / total
            row_verts.append(vert)
        verts.append(row_verts)

    faces = []
    for row in range(len(verts) - 1):
        for col in range(columns - 1):
            face = bm.faces.new((verts[row][col], verts[row][col + 1], verts[row + 1][col + 1], verts[row + 1][col]))
            face.material_index = material_index
            face.smooth = True
            faces.append(face)

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "created_vertices": len(rows) * columns,
        "created_faces": len(faces),
        "material": "Model53_Left_Shoulder_Stitch_Fur",
        "body_line_x": [-0.073, -0.068],
        "arm_root_x": [-0.132, -0.151],
        "note": "Added a subdivided skinned bridge from the red shoulder pivot line to the broken left upper-arm root. Body-side vertices follow chest/shoulder; arm-side vertices follow upper_arm.L.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
