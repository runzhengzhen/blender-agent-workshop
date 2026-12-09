
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


SOURCE_BLEND = Path(_bw_path('inputs/models/model53_rigify_human_metarig.blend'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
LEFT_CHAIN = ["shoulder.L", "upper_arm.L", "forearm.L", "hand.L"]
RIGHT_CHAIN = ["shoulder.R", "upper_arm.R", "forearm.R", "hand.R"]


def set_active_object(obj):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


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


def round_list(values, digits=6):
    return [round(float(value), digits) for value in values]


def mirror_x(vector):
    return Vector((-vector.x, vector.y, vector.z))


def rotate_pose_bone_about_head(pose_bone, rotation_matrix):
    head = pose_bone.head.copy()
    transform = (
        Matrix.Translation(head)
        @ rotation_matrix.to_4x4()
        @ Matrix.Translation(-head)
    )
    pose_bone.matrix = transform @ pose_bone.matrix


def main():
    if Path(bpy.data.filepath) != SOURCE_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    clear_pose(armature)

    right_vectors = {}
    for right_name in RIGHT_CHAIN:
        pb = armature.pose.bones[right_name]
        right_vectors[right_name] = mirror_x((pb.tail - pb.head).copy())

    for left_name, right_name in zip(LEFT_CHAIN, RIGHT_CHAIN):
        pb = armature.pose.bones[left_name]
        current_vector = (pb.tail - pb.head).copy()
        target_vector = right_vectors[right_name].copy()
        delta = current_vector.rotation_difference(target_vector)
        rotate_pose_bone_about_head(pb, delta.to_matrix())
        bpy.context.view_layer.update()

    report = {}
    for left_name in LEFT_CHAIN:
        pb = armature.pose.bones[left_name]
        report[left_name] = {
            "location": round_list(pb.location),
            "rotation": round_list(pb.rotation_euler),
            "head": round_list(pb.head),
            "tail": round_list(pb.tail),
            "vector": round_list(pb.tail - pb.head),
        }

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
