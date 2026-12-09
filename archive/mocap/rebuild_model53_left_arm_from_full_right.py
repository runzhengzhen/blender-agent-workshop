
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_full_right_arm_to_left_rebuild.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_full_right_arm_to_left_rebuild_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
MIRROR_X = 0.0
LEFT_ROOT = Vector((-0.071, -0.112, 0.706))

LEFT_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
RIGHT_GROUPS = {"shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}
GROUP_MIRROR = {
    "shoulder.R": "shoulder.L",
    "upper_arm.R": "upper_arm.L",
    "forearm.R": "forearm.L",
    "hand.R": "hand.L",
}


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def face_group_average(face, deform, indices):
    total = 0.0
    for vert in face.verts:
        weights = vert[deform]
        for index in indices:
            total += weights.get(index, 0.0)
    return total / max(len(face.verts), 1)


def collect_source_and_delete_faces(obj, bm, deform):
    right_indices = group_indices(obj, RIGHT_GROUPS)
    left_indices = group_indices(obj, LEFT_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)
    source = []
    delete = []
    for face in bm.faces:
        center = face_center(face)
        right = face_group_average(face, deform, right_indices)
        left = face_group_average(face, deform, left_indices)
        torso = face_group_average(face, deform, torso_indices)
        if center.x > 0.018 and right >= 0.22:
            source.append(face)
        elif 0.018 < center.x < 0.18 and right >= 0.05 and torso >= 0.08:
            # Root transition faces near the right shoulder socket.
            source.append(face)

        if center.x < -0.018 and left >= 0.18:
            delete.append(face)
        elif -0.20 < center.x < -0.045 and 0.52 <= center.y <= 0.78 and left >= 0.04 and torso >= 0.04:
            # Old left shoulder transition/socket faces and previous repair patches.
            delete.append(face)
    return source, delete


def mirror_weights_to_left(obj, bm, verts):
    deform = bm.verts.layers.deform.verify()
    index_to_name = {group.index: group.name for group in obj.vertex_groups}
    name_to_index = {group.name: group.index for group in obj.vertex_groups}
    for vert in verts:
        original = dict(vert[deform])
        vert[deform].clear()
        for group_index, weight in original.items():
            name = index_to_name.get(group_index)
            if not name:
                continue
            target_name = GROUP_MIRROR.get(name, name)
            target_index = name_to_index.get(target_name)
            if target_index is not None:
                vert[deform][target_index] = weight


def rebuild_mesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()
    source_faces, delete_faces = collect_source_and_delete_faces(obj, bm, deform)

    source_geom = set()
    for face in source_faces:
        source_geom.add(face)
        source_geom.update(face.verts)
        source_geom.update(face.edges)

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    duplicate = bmesh.ops.duplicate(bm, geom=list(source_geom))
    duplicate_verts = [item for item in duplicate["geom"] if isinstance(item, bmesh.types.BMVert)]
    duplicate_faces = [item for item in duplicate["geom"] if isinstance(item, bmesh.types.BMFace)]

    for vert in duplicate_verts:
        vert.co.x = 2.0 * MIRROR_X - vert.co.x
    for face in duplicate_faces:
        face.normal_flip()
        face.smooth = True
    mirror_weights_to_left(obj, bm, duplicate_verts)

    bmesh.ops.delete(bm, geom=delete_faces, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    return {
        "right_source_faces": len(source_faces),
        "left_deleted_faces": len(delete_faces),
        "mirrored_faces_added": len(duplicate_faces),
        "mirrored_vertices_added": len(duplicate_verts),
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
    }


def mirror_point_x0(point):
    return Vector((-point.x, point.y, point.z))


def rebuild_bones(armature):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    report = {}

    shoulder_l = bones["shoulder.L"]
    upper_l = bones["upper_arm.L"]
    forearm_l = bones["forearm.L"]
    hand_l = bones["hand.L"]
    shoulder_r = bones["shoulder.R"]
    upper_r = bones["upper_arm.R"]
    forearm_r = bones["forearm.R"]
    hand_r = bones["hand.R"]

    shoulder_l.tail = LEFT_ROOT
    upper_l.head = LEFT_ROOT
    upper_l.tail = mirror_point_x0(upper_r.tail)
    forearm_l.head = upper_l.tail.copy()
    forearm_l.tail = mirror_point_x0(forearm_r.tail)
    hand_l.head = forearm_l.tail.copy()
    hand_l.tail = mirror_point_x0(hand_r.tail)

    upper_l.parent = shoulder_l
    forearm_l.parent = upper_l
    hand_l.parent = forearm_l
    for bone in (upper_l, forearm_l, hand_l):
        bone.use_connect = False
        bone.use_deform = True

    for name in ("shoulder.L", "upper_arm.L", "forearm.L", "hand.L"):
        bone = bones[name]
        report[name] = {
            "head": [round(value, 6) for value in bone.head],
            "tail": [round(value, 6) for value in bone.tail],
        }
    bpy.ops.object.mode_set(mode="OBJECT")
    return report


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    armature = bpy.data.objects[ARMATURE_NAME]
    mesh_report = rebuild_mesh(obj)
    bone_report = rebuild_bones(armature)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "mirror_x": MIRROR_X,
        "left_root": [round(value, 6) for value in LEFT_ROOT],
        "mesh": mesh_report,
        "bones": bone_report,
        "note": "Deleted the old damaged left arm mesh and rebuilt it from a full mirrored copy of the right arm/root transition. Right-side weights were remapped to left-side groups and upper_arm.L starts at the red-line root.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
