
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json'))
FRONTEND_MAPPING = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig_map.json'))
OUT = Path(_bw_path('mocap/output/blender/model53_weight_assignment_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"


BODY_GROUPS = ("spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.005", "spine.006")
TARGET_BONES = {
    "upper_arm.L": 0.070,
    "forearm.L": 0.070,
    "hand.L": 0.075,
    "upper_arm.R": 0.070,
    "forearm.R": 0.070,
    "hand.R": 0.075,
    "thigh.L": 0.075,
    "shin.L": 0.070,
    "foot.L": 0.075,
    "toe.L": 0.060,
    "thigh.R": 0.075,
    "shin.R": 0.070,
    "foot.R": 0.075,
    "toe.R": 0.060,
    "tail.001": 0.085,
    "tail.002": 0.095,
    "tail.003": 0.095,
    "tail.004": 0.095,
    "ear.L": 0.055,
    "ear.R": 0.055,
}


def world_bbox(meshes):
    bbox_min = Vector((float("inf"), float("inf"), float("inf")))
    bbox_max = Vector((float("-inf"), float("-inf"), float("-inf")))
    for obj in meshes:
        for corner in obj.bound_box:
            v = obj.matrix_world @ Vector(corner)
            bbox_min.x = min(bbox_min.x, v.x)
            bbox_min.y = min(bbox_min.y, v.y)
            bbox_min.z = min(bbox_min.z, v.z)
            bbox_max.x = max(bbox_max.x, v.x)
            bbox_max.y = max(bbox_max.y, v.y)
            bbox_max.z = max(bbox_max.z, v.z)
    return bbox_min, bbox_max, bbox_max - bbox_min


def closest_distance_to_segment(point, head, tail):
    segment = tail - head
    length_sq = segment.length_squared
    if length_sq <= 1e-10:
        return (point - head).length, 0.0
    t = max(0.0, min(1.0, (point - head).dot(segment) / length_sq))
    closest = head + segment * t
    return (point - closest).length, t


def get_or_create_group(mesh, name):
    return mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)


def remove_group_weights(group, indices):
    if not indices:
        return
    try:
        group.remove(indices)
    except RuntimeError:
        pass


def update_mapping_status(report):
    if not OUTPUT_MAPPING.exists():
        return
    data = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    data.setdefault("status", {})["limb_tail_weights_assigned"] = True
    data["status"]["limb_tail_weight_assignment_report"] = str(OUT)
    OUTPUT_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")
    FRONTEND_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    mesh = max(meshes, key=lambda obj: len(obj.data.vertices))
    _, _, bbox_size = world_bbox(meshes)

    bpy.ops.object.mode_set(mode="OBJECT")
    bone_capsules = []
    for name, radius_factor in TARGET_BONES.items():
        bone = armature.data.bones.get(name)
        if not bone:
            continue
        head = armature.matrix_world @ bone.head_local
        tail = armature.matrix_world @ bone.tail_local
        radius = max(max(bbox_size.x, bbox_size.y) * radius_factor, 0.025)
        bone_capsules.append({"name": name, "head": head, "tail": tail, "radius": radius})

    groups = {name: get_or_create_group(mesh, name) for name in set(TARGET_BONES) | set(BODY_GROUPS)}
    assignments = {item["name"]: [] for item in bone_capsules}

    for vertex in mesh.data.vertices:
        point = mesh.matrix_world @ vertex.co
        best_name = None
        best_score = 999.0
        best_distance = 0.0
        for item in bone_capsules:
            distance, _ = closest_distance_to_segment(point, item["head"], item["tail"])
            score = distance / item["radius"]
            if score < best_score:
                best_score = score
                best_name = item["name"]
                best_distance = distance
        if best_name is None or best_score > 1.0:
            continue
        assignments[best_name].append(vertex.index)

    assigned_indices = sorted({idx for indices in assignments.values() for idx in indices})
    cleanup_groups = set(TARGET_BONES) | set(BODY_GROUPS)
    for name in cleanup_groups:
        group = mesh.vertex_groups.get(name)
        if group:
            remove_group_weights(group, assigned_indices)

    for name, indices in assignments.items():
        if indices:
            groups[name].add(indices, 1.0, "REPLACE")

    for obj in meshes:
        modifier = obj.modifiers.get(ARMATURE_NAME) or obj.modifiers.new(ARMATURE_NAME, "ARMATURE")
        modifier.object = armature

    report = {
        "mesh": mesh.name,
        "armature": armature.name,
        "assigned_total_vertices": len(assigned_indices),
        "assignments": {name: len(indices) for name, indices in assignments.items()},
        "note": "Assigned nearest-capsule weights to limb, foot, tail, and ear bones without moving existing bones.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    update_mapping_status(report)

    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(json.dumps(report, indent=2))


main()
