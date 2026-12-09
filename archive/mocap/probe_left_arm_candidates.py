
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Euler, Vector


SOURCE_BLEND = Path(_bw_path('inputs/models/model53_rigify_human_metarig.blend'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
LEFT_CHAIN = ["shoulder.L", "upper_arm.L", "forearm.L", "hand.L"]
RIGHT_CHAIN = ["shoulder.R", "upper_arm.R", "forearm.R", "hand.R"]

CANDIDATES = {
    "historical_demo": {
        "shoulder.L": (0.018, -0.045, -0.221),
        "upper_arm.L": (0.106, -0.049, -1.72),
        "forearm.L": (0.0, 0.0, 0.303),
        "hand.L": (0.0, 0.0, 0.094),
    },
    "stress_primary": {
        "upper_arm.L": (0.18, 0.20, -0.85),
        "forearm.L": (0.0, 0.0, 0.72),
        "hand.L": (0.0, 0.0, 0.55),
    },
    "stress_right_arm_up": {
        "upper_arm.L": (0.0, 0.0, -0.82),
        "forearm.L": (0.0, 0.0, 0.48),
        "hand.L": (0.0, 0.0, 0.12),
    },
    "wide_variant": {
        "upper_arm.L": (-0.08, 0.14, -0.72),
        "forearm.L": (0.0, 0.0, 0.42),
    },
    "historical_soft": {
        "shoulder.L": (0.01, -0.03, -0.16),
        "upper_arm.L": (0.08, -0.02, -1.45),
        "forearm.L": (0.0, 0.0, 0.24),
        "hand.L": (0.0, 0.0, 0.06),
    },
    "historical_deeper": {
        "shoulder.L": (0.03, -0.06, -0.30),
        "upper_arm.L": (0.14, -0.08, -1.95),
        "forearm.L": (0.0, 0.0, 0.34),
        "hand.L": (0.0, 0.0, 0.12),
    },
}


def set_active_object(obj):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def round_list(values, digits=6):
    return [round(float(value), digits) for value in values]


def mirror_x(vector):
    return Vector((-vector.x, vector.y, vector.z))


def clear_pose(armature):
    set_active_object(armature)
    bpy.ops.object.mode_set(mode="POSE")
    if armature.animation_data:
        armature.animation_data.action = None
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = "XYZ"
        pose_bone.location = (0.0, 0.0, 0.0)
        pose_bone.rotation_euler = (0.0, 0.0, 0.0)
        pose_bone.scale = (1.0, 1.0, 1.0)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()


def right_reference(armature):
    ref = {}
    for name in RIGHT_CHAIN:
        pb = armature.pose.bones[name]
        ref[name] = {
            "head": pb.head.copy(),
            "tail": pb.tail.copy(),
            "vector": (pb.tail - pb.head).copy(),
        }
    return ref


def apply_candidate(armature, candidate):
    clear_pose(armature)
    bpy.ops.object.mode_set(mode="POSE")
    for name, rotation in candidate.items():
        pb = armature.pose.bones[name]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler(rotation, "XYZ")
    bpy.context.view_layer.update()


def chain_report(armature, right_ref):
    bones = {}
    all_points = []
    direction_errors = []
    chain_z = []

    for left_name, right_name in zip(LEFT_CHAIN, RIGHT_CHAIN):
        pb = armature.pose.bones[left_name]
        head = pb.head.copy()
        tail = pb.tail.copy()
        vector = tail - head
        expected = mirror_x(right_ref[right_name]["vector"]).normalized()
        actual = vector.normalized()
        direction_error = actual.angle(expected)
        direction_errors.append(direction_error)
        chain_z.append(head.z)
        chain_z.append(tail.z)
        all_points.extend([head, tail])
        bones[left_name] = {
            "head": round_list(head),
            "tail": round_list(tail),
            "vector": round_list(vector),
            "rotation_euler": round_list(pb.rotation_euler),
            "direction_error_deg": round(float(direction_error) * 57.2957795, 3),
        }

    max_positive_x = max(point.x for point in all_points)
    hand_tail = armature.pose.bones["hand.L"].tail
    shoulder_head = armature.pose.bones["shoulder.L"].head
    z_drop = shoulder_head.z - hand_tail.z
    monotonic_z = all(
        chain_z[index] >= chain_z[index + 1] - 1e-6
        for index in range(len(chain_z) - 1)
    )
    score = (
        z_drop * 10.0
        - max(max_positive_x, 0.0) * 30.0
        - sum(direction_errors) * 0.8
        - (0.0 if monotonic_z else 1.5)
    )
    return {
        "bones": bones,
        "metrics": {
            "max_positive_x": round(float(max_positive_x), 6),
            "hand_tail_z": round(float(hand_tail.z), 6),
            "shoulder_head_z": round(float(shoulder_head.z), 6),
            "z_drop": round(float(z_drop), 6),
            "avg_direction_error_deg": round(float(sum(direction_errors) / len(direction_errors)) * 57.2957795, 3),
            "monotonic_z": monotonic_z,
            "score": round(float(score), 6),
        },
    }


def main():
    if Path(bpy.data.filepath) != SOURCE_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    clear_pose(armature)
    right_ref = right_reference(armature)
    report = {}

    for name, candidate in CANDIDATES.items():
        apply_candidate(armature, candidate)
        report[name] = chain_report(armature, right_ref)

    clear_pose(armature)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
