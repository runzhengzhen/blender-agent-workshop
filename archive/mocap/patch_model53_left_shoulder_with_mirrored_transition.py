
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
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_transition_patch_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
CENTER_BONE = "spine"

RIGHT_GROUPS = {"shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}
GROUP_MIRROR = {
    "shoulder.R": "shoulder.L",
    "upper_arm.R": "upper_arm.L",
    "forearm.R": "forearm.L",
    "hand.R": "hand.L",
}


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def face_group_average(obj, poly, indices):
    total = 0.0
    count = 0
    for vertex_index in poly.vertices:
        vertex = obj.data.vertices[vertex_index]
        for ref in vertex.groups:
            if ref.group in indices:
                total += ref.weight
        count += 1
    return total / max(count, 1)


def select_transition_faces(obj):
    right = group_indices(obj, RIGHT_GROUPS)
    torso = group_indices(obj, TORSO_GROUPS)
    selected = []
    for poly in obj.data.polygons:
        c = poly.center
        if not (0.03 <= c.x <= 0.18 and 0.56 <= c.y <= 0.76 and -0.02 <= c.z <= 0.18):
            continue
        right_weight = face_group_average(obj, poly, right)
        torso_weight = face_group_average(obj, poly, torso)
        # These are right shoulder/chest transition faces that were not copied
        # by the left-arm rebuild's right_weight >= 0.24 arm selection.
        if right_weight < 0.24 and torso_weight >= 0.02:
            selected.append(poly.index)
    return selected


def mirror_weights_to_left(obj, bm, verts):
    deform = bm.verts.layers.deform.verify()
    index_to_group = {group.index: group.name for group in obj.vertex_groups}
    group_to_index = {group.name: group.index for group in obj.vertex_groups}
    for vert in verts:
        original = dict(vert[deform])
        vert[deform].clear()
        for group_index, weight in original.items():
            name = index_to_group.get(group_index)
            if not name:
                continue
            target_name = GROUP_MIRROR.get(name, name)
            target_index = group_to_index.get(target_name)
            if target_index is not None:
                vert[deform][target_index] = weight


def add_transition_patch(mesh_obj, center_x):
    source_faces = select_transition_faces(mesh_obj)
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    source_geom = set()
    for index in source_faces:
        if index >= len(bm.faces):
            continue
        face = bm.faces[index]
        source_geom.add(face)
        source_geom.update(face.verts)
        source_geom.update(face.edges)

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    duplicate_result = bmesh.ops.duplicate(bm, geom=list(source_geom))
    duplicate_verts = [item for item in duplicate_result["geom"] if isinstance(item, bmesh.types.BMVert)]
    duplicate_faces = [item for item in duplicate_result["geom"] if isinstance(item, bmesh.types.BMFace)]
    for vert in duplicate_verts:
        vert.co.x = 2.0 * center_x - vert.co.x
        if vert.co.x < center_x:
            vert.co.x -= 0.0015
    for face in duplicate_faces:
        face.normal_flip()
        face.smooth = True
    mirror_weights_to_left(mesh_obj, bm, duplicate_verts)

    bm.normal_update()
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    return {
        "source_faces": len(source_faces),
        "duplicate_faces": len(duplicate_faces),
        "duplicate_vertices": len(duplicate_verts),
        "faces_before": before_faces,
        "faces_after": len(mesh_obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(mesh_obj.data.vertices),
        "outward_x_offset": 0.0015,
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    mesh_obj = bpy.data.objects[MESH_NAME]
    center_bone = armature.data.bones.get(CENTER_BONE)
    center_x = center_bone.head_local.x if center_bone else 0.03
    patch_report = add_transition_patch(mesh_obj, center_x)
    report = {
        "blend": str(BLEND),
        "mesh": mesh_obj.name,
        "center_x": center_x,
        "patch": patch_report,
        "note": "Filled the left shoulder seam by mirroring textured right shoulder transition faces. No shoulder faces were deleted in this patch step.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    FRONTEND_GLB.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
