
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
PAIR_MAP = {
    "shoulder.L": "shoulder.R",
    "upper_arm.L": "upper_arm.R",
    "forearm.L": "forearm.R",
    "hand.L": "hand.R",
}
PARENT_MAP = {
    "shoulder.L": "spine.002",
    "upper_arm.L": "shoulder.L",
    "forearm.L": "upper_arm.L",
    "hand.L": "forearm.L",
}


def set_active_object(obj: bpy.types.Object) -> None:
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def round_list(values, digits=6):
    return [round(float(value), digits) for value in values]


def round_euler(euler, digits=6):
    return [round(float(value), digits) for value in euler]


def mirror_x(vector: Vector) -> Vector:
    return Vector((-vector.x, vector.y, vector.z))


def mirrored_edit_matrix(edit_bone: bpy.types.EditBone) -> Matrix:
    mirrored_head = mirror_x(edit_bone.head)
    mirrored_tail = mirror_x(edit_bone.tail)
    mirrored_z = mirror_x(edit_bone.matrix.to_3x3().col[2]).normalized()
    axis_y = (mirrored_tail - mirrored_head).normalized()
    axis_x = mirrored_z.cross(axis_y).normalized()
    axis_z = axis_y.cross(axis_x).normalized()
    matrix = Matrix.Identity(4)
    matrix.col[0].xyz = axis_x
    matrix.col[1].xyz = axis_y
    matrix.col[2].xyz = axis_z
    matrix.col[3].xyz = mirrored_head
    return matrix


def clear_pose(armature: bpy.types.Object) -> None:
    set_active_object(armature)
    bpy.ops.object.mode_set(mode="POSE")
    if armature.animation_data:
        armature.animation_data.action = None
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = "XYZ"
        pose_bone.matrix_basis = Matrix.Identity(4)
        pose_bone.location = (0.0, 0.0, 0.0)
        pose_bone.scale = (1.0, 1.0, 1.0)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()


def main() -> None:
    if Path(bpy.data.filepath) != SOURCE_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    clear_pose(armature)

    set_active_object(armature)
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = armature.data.edit_bones
    rest_matrices = {name: edit_bones[name].matrix.copy() for name in LEFT_CHAIN}
    parent_rest_matrices = {name: edit_bones[PARENT_MAP[name]].matrix.copy() for name in LEFT_CHAIN}
    target_matrices = {
        name: mirrored_edit_matrix(edit_bones[PAIR_MAP[name]])
        for name in LEFT_CHAIN
    }
    target_lengths = {
        name: float(edit_bones[PAIR_MAP[name]].length)
        for name in LEFT_CHAIN
    }
    bpy.ops.object.mode_set(mode="POSE")

    report = {}
    for name in LEFT_CHAIN:
        pose_bone = armature.pose.bones[name]
        pose_bone.rotation_mode = "XYZ"
        parent_name = PARENT_MAP[name]
        parent_pose_matrix = armature.pose.bones[parent_name].matrix.copy()
        parent_rest_matrix = parent_rest_matrices[name]
        target_matrix = target_matrices[name]
        rest_matrix = rest_matrices[name]
        matrix_basis = (
            rest_matrix.inverted()
            @ parent_rest_matrix
            @ parent_pose_matrix.inverted()
            @ target_matrix
        )
        pose_bone.matrix_basis = matrix_basis
        bpy.context.view_layer.update()

        report[name] = {
            "rotation_euler": round_euler(pose_bone.rotation_euler),
            "matrix_basis_translation": round_list(pose_bone.matrix_basis.to_translation()),
            "head": round_list(pose_bone.head),
            "tail": round_list(pose_bone.tail),
            "target_head": round_list(target_matrix.to_translation()),
            "target_tail": round_list(target_matrix.to_translation() + target_matrix.to_3x3().col[1] * target_lengths[name]),
        }

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
