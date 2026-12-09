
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
OUT = Path(_bw_path('mocap/output/blender/model53_arm_axes_inspect.json'))

BONES = [
    "shoulder.L",
    "upper_arm.L",
    "forearm.L",
    "hand.L",
    "shoulder.R",
    "upper_arm.R",
    "forearm.R",
    "hand.R",
]

PAIRS = [
    ("shoulder.L", "shoulder.R"),
    ("upper_arm.L", "upper_arm.R"),
    ("forearm.L", "forearm.R"),
    ("hand.L", "hand.R"),
]


def round_list(values, digits=6):
    return [round(float(value), digits) for value in values]


def mirror_x(vector):
    return Vector((-vector.x, vector.y, vector.z))


def bone_axes(edit_bone):
    matrix = edit_bone.matrix.copy().to_3x3()
    return {
        "x_axis": round_list(matrix.col[0]),
        "y_axis": round_list(matrix.col[1]),
        "z_axis": round_list(matrix.col[2]),
    }


def bone_snapshot(edit_bone):
    return {
        "head": round_list(edit_bone.head),
        "tail": round_list(edit_bone.tail),
        "vector": round_list(edit_bone.vector),
        "length": round(float(edit_bone.length), 6),
        "roll": round(float(edit_bone.roll), 6),
        "parent": edit_bone.parent.name if edit_bone.parent else None,
        "use_connect": bool(edit_bone.use_connect),
        "axes": bone_axes(edit_bone),
    }


def pair_delta(left_bone, right_bone):
    mirrored_head = mirror_x(right_bone.head)
    mirrored_tail = mirror_x(right_bone.tail)
    return {
        "head_delta_vs_mirrored_right": round_list(left_bone.head - mirrored_head),
        "tail_delta_vs_mirrored_right": round_list(left_bone.tail - mirrored_tail),
        "vector_delta_vs_mirrored_right": round_list(left_bone.vector - mirror_x(right_bone.vector)),
        "roll_sum_left_plus_right": round(float(left_bone.roll + right_bone.roll), 6),
        "length_delta": round(float(left_bone.length - right_bone.length), 6),
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")

    bones = armature.data.edit_bones
    report = {
        "blend": str(BLEND),
        "bones": {name: bone_snapshot(bones[name]) for name in BONES if bones.get(name)},
        "pairs": {
            f"{left}__{right}": pair_delta(bones[left], bones[right])
            for left, right in PAIRS
            if bones.get(left) and bones.get(right)
        },
    }

    bpy.ops.object.mode_set(mode="OBJECT")
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
