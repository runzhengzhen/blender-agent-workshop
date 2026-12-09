
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import math
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Euler, Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json'))
FRONTEND_MAPPING = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig_map.json'))
OUT = Path(_bw_path('mocap/output/blender/model53_rig_acceptance_finalize_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
ACTION_NAME = "Model53_Acceptance_Poses"


def get_or_create_group(mesh, name):
    return mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)


def read_vertex_weights(mesh, vertex):
    index_to_name = {group.index: group.name for group in mesh.vertex_groups}
    return {index_to_name[item.group]: item.weight for item in vertex.groups if item.group in index_to_name}


def remove_weights(mesh, vertex_indices, group_names):
    for name in group_names:
        group = mesh.vertex_groups.get(name)
        if not group:
            continue
        try:
            group.remove(vertex_indices)
        except RuntimeError:
            pass


def add_weight_batches(mesh, assignments):
    buckets = defaultdict(list)
    for vertex_index, weights in assignments.items():
        total = sum(max(0.0, weight) for weight in weights.values())
        if total <= 0:
            continue
        for name, weight in weights.items():
            normalized = max(0.0, weight) / total
            if normalized <= 0.005:
                continue
            rounded = max(0.01, min(1.0, round(normalized / 0.02) * 0.02))
            buckets[(name, rounded)].append(vertex_index)
    for (name, weight), indices in buckets.items():
        get_or_create_group(mesh, name).add(indices, weight, "REPLACE")
    return len(buckets)


def blend_zone(mesh, armature, point, radius, target_weights, cleanup_groups, strength=0.85):
    affected = {}
    point_world = armature.matrix_world @ point
    for vertex in mesh.data.vertices:
        vertex_world = mesh.matrix_world @ vertex.co
        distance = (vertex_world - point_world).length
        if distance > radius:
            continue
        factor = (1.0 - distance / radius) ** 2 * strength
        current = read_vertex_weights(mesh, vertex)
        names = set(current) | set(target_weights)
        blended = {}
        for name in names:
            blended[name] = current.get(name, 0.0) * (1.0 - factor) + target_weights.get(name, 0.0) * factor
        affected[vertex.index] = blended

    remove_weights(mesh, list(affected), cleanup_groups)
    bucket_count = add_weight_batches(mesh, affected)
    return {"affected_vertices": len(affected), "weight_buckets": bucket_count}


def apply_transition_weight_refine(mesh, armature):
    bones = armature.data.bones
    cleanup = {
        "spine",
        "spine.001",
        "spine.002",
        "spine.003",
        "spine.004",
        "shoulder.L",
        "shoulder.R",
        "upper_arm.L",
        "upper_arm.R",
        "forearm.L",
        "forearm.R",
        "pelvis.L",
        "pelvis.R",
        "thigh.L",
        "thigh.R",
        "shin.L",
        "shin.R",
        "tail.001",
        "tail.002",
        "tail.003",
    }
    zones = {}
    specs = [
        ("left_shoulder", "upper_arm.L", "head", 0.075, {"spine.002": 0.30, "shoulder.L": 0.35, "upper_arm.L": 0.35}),
        ("right_shoulder", "upper_arm.R", "head", 0.075, {"spine.002": 0.30, "shoulder.R": 0.35, "upper_arm.R": 0.35}),
        ("left_hip", "thigh.L", "head", 0.080, {"spine": 0.30, "pelvis.L": 0.35, "thigh.L": 0.35}),
        ("right_hip", "thigh.R", "head", 0.080, {"spine": 0.30, "pelvis.R": 0.35, "thigh.R": 0.35}),
        ("tail_root", "tail.001", "head", 0.095, {"spine": 0.45, "tail.001": 0.40, "tail.002": 0.15}),
        ("neck_base", "spine.003", "head", 0.090, {"spine.002": 0.35, "spine.003": 0.45, "spine.004": 0.20}),
        ("neck_head", "spine.003", "tail", 0.085, {"spine.003": 0.35, "spine.004": 0.65}),
    ]
    for label, bone_name, endpoint, radius, weights in specs:
        bone = bones.get(bone_name)
        if not bone:
            zones[label] = {"missing_bone": bone_name}
            continue
        point = bone.head_local if endpoint == "head" else bone.tail_local
        zones[label] = blend_zone(mesh, armature, point, radius, weights, cleanup)
    return zones


def clear_pose(armature):
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = Euler((0, 0, 0), "XYZ")
        pose_bone.location = (0, 0, 0)
        pose_bone.scale = (1, 1, 1)


def keyframe_pose(armature, frame, rotations, label):
    bpy.context.scene.frame_set(frame)
    clear_pose(armature)
    for name, rotation in rotations.items():
        pose_bone = armature.pose.bones.get(name)
        if not pose_bone:
            continue
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = Euler(tuple(math.radians(value) for value in rotation), "XYZ")
    for pose_bone in armature.pose.bones:
        pose_bone.keyframe_insert("rotation_euler", frame=frame)
    return {"frame": frame, "label": label, "rotated_bones": list(rotations)}


def create_acceptance_action(armature):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")

    action = bpy.data.actions.get(ACTION_NAME)
    if action:
        bpy.data.actions.remove(action)
    action = bpy.data.actions.new(ACTION_NAME)
    armature.animation_data_create()
    armature.animation_data.action = action

    poses = [
        keyframe_pose(armature, 1, {}, "rest"),
        keyframe_pose(armature, 20, {"upper_arm.L": (0, 0, -38), "forearm.L": (0, 0, 48), "hand.L": (0, 0, 18)}, "raise_left_paw"),
        keyframe_pose(armature, 40, {"upper_arm.R": (0, 0, -38), "forearm.R": (0, 0, 48), "hand.R": (0, 0, 18)}, "raise_right_paw"),
        keyframe_pose(armature, 60, {"thigh.L": (0, 0, 26), "shin.L": (0, 0, -32), "foot.L": (0, 0, 14), "thigh.R": (0, 0, -26), "shin.R": (0, 0, 32), "foot.R": (0, 0, -14), "spine": (0, 0, 7)}, "squat"),
        keyframe_pose(armature, 80, {"tail.001": (0, 0, 20), "tail.002": (0, 0, 28), "tail.003": (0, 0, 24), "tail.004": (0, 0, 18)}, "tail_swing_left"),
        keyframe_pose(armature, 100, {"tail.001": (0, 0, -20), "tail.002": (0, 0, -28), "tail.003": (0, 0, -24), "tail.004": (0, 0, -18)}, "tail_swing_right"),
        keyframe_pose(armature, 120, {"spine.003": (10, 0, 0), "spine.004": (12, 0, 0)}, "nod"),
        keyframe_pose(armature, 140, {"spine.003": (0, 0, 8), "spine.004": (0, 12, 12)}, "head_turn"),
    ]
    clear_pose(armature)
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 140
    bpy.ops.object.mode_set(mode="OBJECT")
    return poses


def fix_parenting(mesh, armature):
    world = mesh.matrix_world.copy()
    mesh.parent = armature
    mesh.matrix_parent_inverse = armature.matrix_world.inverted()
    mesh.matrix_world = world
    modifier = mesh.modifiers.get(ARMATURE_NAME) or mesh.modifiers.new(ARMATURE_NAME, "ARMATURE")
    modifier.object = armature
    return {"mesh_parent": mesh.parent.name if mesh.parent else None, "modifier_object": modifier.object.name if modifier.object else None}


def limit_and_normalize_influences(mesh, limit=4):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    before = sum(1 for vertex in mesh.data.vertices if len(vertex.groups) > limit)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=limit)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    after = sum(1 for vertex in mesh.data.vertices if len(vertex.groups) > limit)
    return {
        "limit": limit,
        "vertices_over_limit_before": before,
        "vertices_over_limit_after": after,
    }


def update_mapping_status(report):
    if not OUTPUT_MAPPING.exists():
        return
    data = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    data.setdefault("status", {})["transition_weights_refined"] = True
    data["status"]["acceptance_action"] = ACTION_NAME
    data["status"]["mesh_parented_to_armature"] = True
    data["status"]["rig_acceptance_finalize_report"] = str(OUT)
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

    bpy.ops.object.mode_set(mode="OBJECT")
    parent_report = fix_parenting(mesh, armature)
    transition_report = apply_transition_weight_refine(mesh, armature)

    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    influence_report = limit_and_normalize_influences(mesh, limit=4)

    poses = create_acceptance_action(armature)

    report = {
        "mesh": mesh.name,
        "armature": armature.name,
        "parenting": parent_report,
        "transition_weight_zones": transition_report,
        "influence_limit": influence_report,
        "acceptance_action": ACTION_NAME,
        "acceptance_poses": poses,
        "note": "Refined shoulder/hip/tail-root/neck transitions, added acceptance pose action, and parented mesh to armature.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    update_mapping_status(report)

    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
