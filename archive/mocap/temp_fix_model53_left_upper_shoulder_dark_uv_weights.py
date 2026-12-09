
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
MAP = Path(_bw_path('mocap/output/blender/model53_left_upper_shoulder_dark_uv_fix_map.json'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_upper_shoulder_dark_uv_weights_temp_report.json'))
MESH_NAME = "Model53_Mesh"
REPLACE_GROUPS = {"spine", "spine.001", "spine.002", "spine.003", "shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}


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
    arm_t = smoothstep(-0.090, -0.155, vert.co.x)
    high = smoothstep(0.60, 0.748, vert.co.y)
    upper_w = 0.10 + 0.52 * arm_t
    shoulder_w = 0.44 - 0.06 * arm_t + 0.08 * high
    spine3_w = 0.34 * (1.0 - arm_t)
    spine2_w = max(0.02, 0.10 * (1.0 - arm_t))
    total = upper_w + shoulder_w + spine3_w + spine2_w
    weights[spine2] = spine2_w / total
    weights[spine3] = spine3_w / total
    weights[shoulder] = shoulder_w / total
    weights[upper] = upper_w / total


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    mapping = json.loads(MAP.read_text(encoding="utf-8"))["mapping"]
    obj = bpy.data.objects[MESH_NAME]

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.active
    touched_verts = set()
    patched_faces = 0
    patched_loops = 0
    for face_id, info in mapping.items():
        index = int(face_id)
        if index >= len(bm.faces):
            continue
        face = bm.faces[index]
        face.material_index = 0
        face.smooth = True
        patched_faces += 1
        for loop, uv in zip(face.loops, info["uvs"]):
            if uv_layer:
                loop[uv_layer].uv = uv
            touched_verts.add(loop.vert)
            patched_loops += 1

    for vert in touched_verts:
        assign_weights(obj, deform, vert)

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
        "patched_faces": patched_faces,
        "patched_loops": patched_loops,
        "reweighted_vertices": len(touched_verts),
        "note": "Temporary GLB preview only. Reassigned dark left-upper-shoulder UVs to nearby bright fur UVs and smoothed shoulder/root weights.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
