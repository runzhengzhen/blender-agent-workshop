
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
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_rest_symmetry_fix_report.json'))

PAIRS = [
    ("shoulder.R", "shoulder.L", "spine.002"),
    ("upper_arm.R", "upper_arm.L", "shoulder.L"),
    ("forearm.R", "forearm.L", "upper_arm.L"),
    ("hand.R", "hand.L", "forearm.L"),
]


def round_list(values, digits=6):
    return [round(float(value), digits) for value in values]


def mirror_x(vector: Vector) -> Vector:
    return Vector((-vector.x, vector.y, vector.z))


def set_active_object(obj: bpy.types.Object) -> None:
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def enter_edit_mode(obj: bpy.types.Object) -> bpy.types.ArmatureEditBones:
    set_active_object(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    return obj.data.edit_bones


def bone_axes(edit_bone: bpy.types.EditBone):
    matrix = edit_bone.matrix.copy().to_3x3()
    return {
        "x_axis": round_list(matrix.col[0]),
        "y_axis": round_list(matrix.col[1]),
        "z_axis": round_list(matrix.col[2]),
    }


def fix_left_bones(armature: bpy.types.Object):
    bones = enter_edit_mode(armature)
    report = {}

    for right_name, left_name, parent_name in PAIRS:
        right = bones[right_name]
        left = bones[left_name]
        parent = bones[parent_name]

        right_matrix = right.matrix.copy().to_3x3()
        mirrored_head = mirror_x(right.head)
        mirrored_tail = mirror_x(right.tail)
        mirrored_z = mirror_x(right_matrix.col[2]).normalized()

        left.parent = parent
        left.use_connect = right.use_connect
        left.use_deform = right.use_deform
        left.head = mirrored_head
        left.tail = mirrored_tail
        left.align_roll(mirrored_z)

        report[left_name] = {
            "parent": left.parent.name if left.parent else None,
            "use_connect": bool(left.use_connect),
            "head": round_list(left.head),
            "tail": round_list(left.tail),
            "roll": round(float(left.roll), 6),
            "axes": bone_axes(left),
            "mirrored_from": right_name,
            "target_z_axis": round_list(mirrored_z),
        }

    bpy.ops.object.mode_set(mode="OBJECT")
    return report


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    report = {
        "blend": str(BLEND),
        "bones": fix_left_bones(armature),
        "note": "Mirrored left shoulder/arm rest pose from the right side, including head/tail, parent/use_connect, and roll alignment via mirrored right-side z-axis.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
