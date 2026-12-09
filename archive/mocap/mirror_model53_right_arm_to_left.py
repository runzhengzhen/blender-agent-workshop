
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
SOURCE_BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_relayout.blend'))
CURRENT_BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_right_arm_mirror_rebuild.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_right_arm_mirror_rebuild_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
CENTER_BONE = "spine"

LEFT_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
RIGHT_GROUPS = {"shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
TRANSITION_GROUPS = {"spine.001", "spine.002", "spine.003", "shoulder.L", "upper_arm.L"}
REWEIGHT_GROUPS = LEFT_GROUPS | TRANSITION_GROUPS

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


def select_arm_faces(obj, center_x):
    left_indices = group_indices(obj, LEFT_GROUPS)
    right_indices = group_indices(obj, RIGHT_GROUPS)
    left_faces = []
    right_faces = []
    for poly in obj.data.polygons:
        center = poly.center
        left_weight = face_group_average(obj, poly, left_indices)
        right_weight = face_group_average(obj, poly, right_indices)
        if center.x < center_x and left_weight >= 0.55:
            left_faces.append(poly.index)
        if center.x > center_x and right_weight >= 0.24:
            right_faces.append(poly.index)
    return left_faces, right_faces


def mirror_right_weights_to_left(obj, bm, verts):
    deform = bm.verts.layers.deform.verify()
    index_to_group = {group.index: group.name for group in obj.vertex_groups}
    group_to_index = {group.name: group.index for group in obj.vertex_groups}
    for vert in verts:
        weights = dict(vert[deform])
        vert[deform].clear()
        for group_index, weight in weights.items():
            name = index_to_group.get(group_index)
            if not name:
                continue
            mirrored_name = GROUP_MIRROR.get(name, name)
            mirrored_index = group_to_index.get(mirrored_name)
            if mirrored_index is not None:
                vert[deform][mirrored_index] = weight


def rebuild_left_arm_mesh(obj, armature, center_x):
    left_faces, right_faces = select_arm_faces(obj, center_x)
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    source_faces = [bm.faces[index] for index in right_faces if index < len(bm.faces)]
    source_geom = set(source_faces)
    for face in source_faces:
        source_geom.update(face.verts)
        source_geom.update(face.edges)

    duplicate_result = bmesh.ops.duplicate(bm, geom=list(source_geom))
    duplicate_verts = [item for item in duplicate_result["geom"] if isinstance(item, bmesh.types.BMVert)]
    duplicate_faces = [item for item in duplicate_result["geom"] if isinstance(item, bmesh.types.BMFace)]
    for vert in duplicate_verts:
        vert.co.x = 2.0 * center_x - vert.co.x
    for face in duplicate_faces:
        face.normal_flip()
    mirror_right_weights_to_left(obj, bm, duplicate_verts)

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    delete_faces = [bm.faces[index] for index in left_faces if index < len(bm.faces)]
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=delete_faces, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    after_faces = len(bm.faces)
    after_verts = len(bm.verts)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    return {
        "center_x": center_x,
        "left_faces_removed": len(left_faces),
        "right_faces_duplicated": len(right_faces),
        "duplicated_faces_created": len(duplicate_faces),
        "faces_before": before_faces,
        "faces_after": after_faces,
        "vertices_before": before_verts,
        "vertices_after": after_verts,
        "faces_delta": after_faces - before_faces,
        "vertices_delta": after_verts - before_verts,
    }


def mirror_point(point, center_x):
    return (2.0 * center_x - point.x, point.y, point.z)


def set_bone(edit_bones, name, head, tail, parent=None):
    bone = edit_bones.get(name)
    if not bone:
        return False
    bone.head = head
    bone.tail = tail
    if parent and edit_bones.get(parent):
        bone.parent = edit_bones[parent]
    bone.use_connect = False
    bone.use_deform = True
    return True


def mirror_right_arm_bones_to_left(armature, center_x):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    report = {}
    pairs = [
        ("shoulder.L", "shoulder.R", "spine.002"),
        ("upper_arm.L", "upper_arm.R", "shoulder.L"),
        ("forearm.L", "forearm.R", "upper_arm.L"),
        ("hand.L", "hand.R", "forearm.L"),
    ]
    for left_name, right_name, parent in pairs:
        right = bones.get(right_name)
        if not right:
            report[left_name] = {"changed": False, "reason": f"missing {right_name}"}
            continue
        changed = set_bone(bones, left_name, mirror_point(right.head, center_x), mirror_point(right.tail, center_x), parent)
        left = bones.get(left_name)
        report[left_name] = {
            "changed": changed,
            "head": [round(value, 6) for value in left.head] if left else None,
            "tail": [round(value, 6) for value in left.tail] if left else None,
        }
    bpy.ops.object.mode_set(mode="OBJECT")
    return report


def distance_to_segment(point, head, tail):
    segment = tail - head
    length_sq = segment.length_squared
    if length_sq <= 1e-10:
        return (point - head).length
    t = max(0.0, min(1.0, (point - head).dot(segment) / length_sq))
    closest = head + segment * t
    return (point - closest).length


def vertex_weight_names(mesh_obj, vertex):
    by_index = {group.index: group.name for group in mesh_obj.vertex_groups}
    return {by_index[item.group]: item.weight for item in vertex.groups if item.group in by_index}


def get_or_create_group(mesh_obj, name):
    return mesh_obj.vertex_groups.get(name) or mesh_obj.vertex_groups.new(name=name)


def add_bucketed_weights(mesh_obj, assignments):
    buckets = defaultdict(list)
    for vertex_index, weights in assignments.items():
        total = sum(max(0.0, weight) for weight in weights.values())
        if total <= 0:
            continue
        for name, weight in weights.items():
            normalized = max(0.0, weight) / total
            if normalized <= 0.006:
                continue
            rounded = max(0.01, min(1.0, round(normalized / 0.02) * 0.02))
            buckets[(name, rounded)].append(vertex_index)
    for (name, weight), indices in buckets.items():
        get_or_create_group(mesh_obj, name).add(indices, weight, "REPLACE")
    return len(buckets)


def reweight_left_arm(mesh_obj, armature):
    bones = armature.data.bones
    capsules = []
    for name, radius in (
        ("spine.002", 0.08),
        ("spine.003", 0.065),
        ("shoulder.L", 0.075),
        ("upper_arm.L", 0.1),
        ("forearm.L", 0.1),
        ("hand.L", 0.11),
    ):
        bone = bones.get(name)
        if not bone:
            continue
        capsules.append(
            {
                "name": name,
                "head": armature.matrix_world @ bone.head_local,
                "tail": armature.matrix_world @ bone.tail_local,
                "radius": radius,
            }
        )

    assignments = {}
    affected = []
    for vertex in mesh_obj.data.vertices:
        current = vertex_weight_names(mesh_obj, vertex)
        if sum(current.get(name, 0.0) for name in LEFT_GROUPS) <= 0.04:
            continue
        point = mesh_obj.matrix_world @ vertex.co
        candidates = []
        for capsule in capsules:
            normalized = distance_to_segment(point, capsule["head"], capsule["tail"]) / capsule["radius"]
            if normalized <= 1.0:
                candidates.append((capsule["name"], (1.0 - normalized) ** 2.4))
        if not candidates:
            continue
        candidates.sort(key=lambda item: item[1], reverse=True)
        weights = {name: weight for name, weight in candidates[:4]}
        shoulder_head = armature.matrix_world @ bones["upper_arm.L"].head_local
        if (point - shoulder_head).length <= 0.11:
            weights["spine.002"] = max(weights.get("spine.002", 0.0), 0.28)
            weights["shoulder.L"] = max(weights.get("shoulder.L", 0.0), 0.36)
            weights["upper_arm.L"] = max(weights.get("upper_arm.L", 0.0), 0.36)
        assignments[vertex.index] = weights
        affected.append(vertex.index)

    for name in REWEIGHT_GROUPS:
        group = mesh_obj.vertex_groups.get(name)
        if not group:
            continue
        try:
            group.remove(affected)
        except RuntimeError:
            pass
    bucket_count = add_bucketed_weights(mesh_obj, assignments)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    return {"affected_vertices": len(affected), "weight_bucket_count": bucket_count}


def export_outputs():
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    FRONTEND_GLB.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)


def main():
    if not CURRENT_BACKUP.exists():
        shutil.copy2(BLEND, CURRENT_BACKUP)
    restored_from_backup = False
    if SOURCE_BACKUP.exists():
        shutil.copy2(SOURCE_BACKUP, BLEND)
        restored_from_backup = True

    if restored_from_backup or Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    mesh_obj = bpy.data.objects.get(MESH_NAME)
    if armature is None or mesh_obj is None:
        raise RuntimeError("Model53 armature or mesh missing")

    center_bone = armature.data.bones.get(CENTER_BONE)
    center_x = center_bone.head_local.x if center_bone else 0.03
    mesh_report = rebuild_left_arm_mesh(mesh_obj, armature, center_x)
    bone_report = mirror_right_arm_bones_to_left(armature, center_x)
    reweight_report = reweight_left_arm(mesh_obj, armature)

    report = {
        "source_backup": str(SOURCE_BACKUP),
        "current_backup": str(CURRENT_BACKUP),
        "blend": str(BLEND),
        "mesh": mesh_obj.name,
        "armature": armature.name,
        "mesh_rebuild": mesh_report,
        "bone_mirror": bone_report,
        "reweight": reweight_report,
        "outputs": {"glb": str(OUTPUT_GLB), "frontend_glb": str(FRONTEND_GLB)},
        "note": "Replaced the raised left arm mesh with a mirrored copy of the lowered right arm, remapped right arm weights to left arm weights, mirrored the left arm bones from the right side, then repainted left shoulder transition weights.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    export_outputs()
    print(json.dumps(report, indent=2))


main()
