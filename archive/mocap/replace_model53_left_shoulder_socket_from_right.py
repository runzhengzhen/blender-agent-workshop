
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from collections import deque
from pathlib import Path

import bmesh
import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_socket_replace.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_socket_replace_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
CENTER_BONE = "spine"

LEFT_ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
RIGHT_ARM_GROUPS = {"shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}
GROUP_MIRROR = {
    "shoulder.R": "shoulder.L",
    "upper_arm.R": "upper_arm.L",
    "forearm.R": "forearm.L",
    "hand.R": "hand.L",
}


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def face_group_average(face, deform, indices):
    total = 0.0
    for vert in face.verts:
        weights = vert[deform]
        for index in indices:
            total += weights.get(index, 0.0)
    return total / max(len(face.verts), 1)


def edge_stats(face):
    lengths = []
    verts = list(face.verts)
    for i, vert in enumerate(verts):
        for other in verts[i + 1 :]:
            lengths.append((vert.co - other.co).length)
    if not lengths:
        return 0.0, 0.0
    longest = max(lengths)
    shortest = min((length for length in lengths if length > 1e-8), default=longest)
    return longest, longest / max(shortest, 1e-8)


def connected_components(faces):
    remaining = set(faces)
    components = []
    while remaining:
        seed = next(iter(remaining))
        queue = deque([seed])
        remaining.remove(seed)
        component = set()
        while queue:
            face = queue.popleft()
            component.add(face)
            for edge in face.edges:
                for linked in edge.link_faces:
                    if linked in remaining:
                        remaining.remove(linked)
                        queue.append(linked)
        components.append(component)
    return components


def component_summary(component, deform, left_indices, torso_indices):
    centers = [face_center(face) for face in component]
    center = sum(centers, centers[0] * 0.0) / len(centers)
    verts = {vert for face in component for vert in face.verts}
    left = sum(face_group_average(face, deform, left_indices) for face in component) / len(component)
    torso = sum(face_group_average(face, deform, torso_indices) for face in component) / len(component)
    return {
        "face_count": len(component),
        "center": center,
        "min": [min(vert.co.x for vert in verts), min(vert.co.y for vert in verts), min(vert.co.z for vert in verts)],
        "max": [max(vert.co.x for vert in verts), max(vert.co.y for vert in verts), max(vert.co.z for vert in verts)],
        "avg_left_weight": left,
        "avg_torso_weight": torso,
    }


def should_remove_left_socket(summary):
    c = summary["center"]
    count = summary["face_count"]
    left = summary["avg_left_weight"]
    min_x, min_y, min_z = summary["min"]
    max_x, max_y, max_z = summary["max"]
    if not (-0.21 <= c.x <= -0.085 and 0.555 <= c.y <= 0.725 and -0.005 <= c.z <= 0.13):
        return ""
    if min_y < 0.545 or max_y > 0.742 or min_z < -0.008 or max_z > 0.145:
        return ""
    if 7000 <= count <= 9500 and left >= 0.55:
        return "main_disconnected_socket_web"
    if 800 <= count <= 5000 and left >= 0.96:
        return "pure_arm_socket_splinter"
    if 450 <= count <= 1300 and left >= 0.95:
        return "small_arm_socket_splinter"
    return ""


def collect_left_socket_faces(obj, bm, deform):
    left_indices = group_indices(obj, LEFT_ARM_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)
    candidates = []
    for face in bm.faces:
        center = face_center(face)
        if not (-0.215 <= center.x <= -0.075 and 0.55 <= center.y <= 0.735 and -0.01 <= center.z <= 0.15):
            continue
        left = face_group_average(face, deform, left_indices)
        if left < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.0 or face.calc_area() < 0.0000012:
            candidates.append(face)

    selected = []
    summaries = []
    for component in connected_components(candidates):
        summary = component_summary(component, deform, left_indices, torso_indices)
        reason = should_remove_left_socket(summary)
        if not reason:
            continue
        selected.extend(component)
        summaries.append(
            {
                "reason": reason,
                "face_count": summary["face_count"],
                "center": [round(summary["center"].x, 6), round(summary["center"].y, 6), round(summary["center"].z, 6)],
                "avg_left_weight": round(summary["avg_left_weight"], 4),
                "avg_torso_weight": round(summary["avg_torso_weight"], 4),
            }
        )
    return selected, summaries


def collect_right_socket_faces(obj, bm, deform):
    right_indices = group_indices(obj, RIGHT_ARM_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)
    source = []
    for face in bm.faces:
        center = face_center(face)
        if not (0.072 <= center.x <= 0.225 and 0.548 <= center.y <= 0.742 and -0.006 <= center.z <= 0.155):
            continue
        right = face_group_average(face, deform, right_indices)
        torso = face_group_average(face, deform, torso_indices)
        if right >= 0.18 or (right >= 0.04 and torso >= 0.1):
            source.append(face)
    return source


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


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    armature = bpy.data.objects[ARMATURE_NAME]
    obj = bpy.data.objects[MESH_NAME]
    center_bone = armature.data.bones.get(CENTER_BONE)
    center_x = center_bone.head_local.x if center_bone else 0.0311618

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()

    right_source = collect_right_socket_faces(obj, bm, deform)
    source_geom = set()
    for face in right_source:
        source_geom.add(face)
        source_geom.update(face.verts)
        source_geom.update(face.edges)

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    duplicate = bmesh.ops.duplicate(bm, geom=list(source_geom))
    duplicate_verts = [item for item in duplicate["geom"] if isinstance(item, bmesh.types.BMVert)]
    duplicate_faces = [item for item in duplicate["geom"] if isinstance(item, bmesh.types.BMFace)]
    for vert in duplicate_verts:
        vert.co.x = 2.0 * center_x - vert.co.x
        # Put the mirrored shoulder socket a touch closer to the torso line so
        # the arm visibly starts from the red-marked shoulder edge.
        if vert.co.x < center_x:
            vert.co.x += 0.012
            vert.co.z += 0.002
    for face in duplicate_faces:
        face.normal_flip()
        face.smooth = True
    mirror_weights_to_left(obj, bm, duplicate_verts)

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    left_remove, removed_summaries = collect_left_socket_faces(obj, bm, deform)
    bmesh.ops.delete(bm, geom=left_remove, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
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
        "center_x": center_x,
        "right_source_faces": len(right_source),
        "mirrored_faces_added": len(duplicate_faces),
        "mirrored_vertices_added": len(duplicate_verts),
        "left_faces_removed": len(left_remove),
        "removed_components": removed_summaries,
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "note": "Replaced the broken left shoulder socket with a mirrored connected right shoulder/upper-arm socket, then removed only the disconnected left socket splinter components.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
