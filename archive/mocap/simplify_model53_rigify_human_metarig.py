
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Vector


ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json'))

PRIMARY_KEEP = {
    "spine",
    "spine.001",
    "spine.002",
    "spine.003",
    "spine.004",
    "spine.005",
    "spine.006",
    "shoulder.L",
    "upper_arm.L",
    "forearm.L",
    "hand.L",
    "shoulder.R",
    "upper_arm.R",
    "forearm.R",
    "hand.R",
    "pelvis.L",
    "thigh.L",
    "shin.L",
    "foot.L",
    "toe.L",
    "pelvis.R",
    "thigh.R",
    "shin.R",
    "foot.R",
    "toe.R",
    "ear.L",
    "ear.R",
}

MP_KEEP = {
    "MP_11_LeftShoulder",
    "MP_12_RightShoulder",
    "MP_13_LeftElbow",
    "MP_14_RightElbow",
    "MP_15_LeftWrist",
    "MP_16_RightWrist",
    "MP_23_LeftHip",
    "MP_24_RightHip",
    "MP_25_LeftKnee",
    "MP_26_RightKnee",
    "MP_27_LeftAnkle",
    "MP_28_RightAnkle",
    "MP_29_LeftHeel",
    "MP_30_RightHeel",
    "MP_31_LeftFootIndex",
    "MP_32_RightFootIndex",
}

FACE_PREFIXES = (
    "face",
    "nose",
    "lip.",
    "jaw",
    "chin",
    "brow.",
    "lid.",
    "forehead.",
    "temple.",
    "cheek.",
    "eye.",
    "teeth.",
    "tongue",
)
FINGER_PREFIXES = ("palm.", "f_", "thumb.")


def should_delete_bone(name):
    if name in PRIMARY_KEEP or name in MP_KEEP:
        return False
    if name.startswith("MP_"):
        return True
    if name.startswith(FACE_PREFIXES) or name.startswith(FINGER_PREFIXES):
        return True
    if name.startswith("ear.") or name.startswith("breast.") or name.startswith("heel."):
        return True
    return name not in PRIMARY_KEEP


def align_chain_joint(edit_bones, parent_name, child_name, endpoint="tail", connect=True):
    parent = edit_bones.get(parent_name)
    child = edit_bones.get(child_name)
    if not parent or not child:
        return False

    old_parent_tail = parent.tail.copy()
    old_child_head = child.head.copy()
    if endpoint == "tail":
        parent.tail = child.head
    else:
        child.head = parent.head

    if (parent.tail - parent.head).length < 0.001:
        direction = child.tail - child.head
        if direction.length < 0.001:
            direction = Vector((0, 0, 0.03))
        parent.tail = parent.head + direction.normalized() * 0.03

    if (child.tail - child.head).length < 0.001:
        direction = parent.tail - parent.head
        if direction.length < 0.001:
            direction = Vector((0, 0, 0.03))
        child.tail = child.head + direction.normalized() * 0.03

    child.parent = parent
    child.use_connect = bool(connect)
    child.roll = 0
    return (old_parent_tail - parent.tail).length > 0.00001 or (old_child_head - child.head).length > 0.00001


def simplify_armature():
    armature = bpy.data.objects.get(ARMATURE_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")

    bones = armature.data.edit_bones
    before = len(bones)
    delete_names = [bone.name for bone in bones if should_delete_bone(bone.name)]
    for name in delete_names:
        bone = bones.get(name)
        if bone:
            bones.remove(bone)

    snapped = 0
    chains = [
        ("spine", "spine.001"),
        ("spine.001", "spine.002"),
        ("spine.002", "spine.003"),
        ("spine.003", "spine.004"),
        ("spine.004", "spine.005"),
        ("spine.005", "spine.006"),
        ("shoulder.L", "upper_arm.L"),
        ("upper_arm.L", "forearm.L"),
        ("forearm.L", "hand.L"),
        ("shoulder.R", "upper_arm.R"),
        ("upper_arm.R", "forearm.R"),
        ("forearm.R", "hand.R"),
        ("spine", "pelvis.L", "head", False),
        ("pelvis.L", "thigh.L"),
        ("thigh.L", "shin.L"),
        ("shin.L", "foot.L"),
        ("foot.L", "toe.L"),
        ("spine", "pelvis.R", "head", False),
        ("pelvis.R", "thigh.R"),
        ("thigh.R", "shin.R"),
        ("shin.R", "foot.R"),
        ("foot.R", "toe.R"),
    ]
    for chain in chains:
        parent_name, child_name = chain[:2]
        endpoint = chain[2] if len(chain) > 2 else "tail"
        connect = chain[3] if len(chain) > 3 else True
        if align_chain_joint(bones, parent_name, child_name, endpoint=endpoint, connect=connect):
            snapped += 1

    for bone in bones:
        bone.use_deform = bone.name in PRIMARY_KEEP
        if bone.name.startswith("MP_"):
            bone.use_deform = False

    layout = {
        bone.name: {
            "head": [round(v, 6) for v in bone.head],
            "tail": [round(v, 6) for v in bone.tail],
            "parent": bone.parent.name if bone.parent else None,
            "use_deform": bone.use_deform,
        }
        for bone in bones
    }
    remaining = list(layout.keys())
    bpy.ops.object.mode_set(mode="OBJECT")
    return {
        "before": before,
        "after": len(remaining),
        "deleted": delete_names,
        "snapped": snapped,
        "remaining": remaining,
        "layout": layout,
    }


def update_mapping(summary):
    if not OUTPUT_MAPPING.exists():
        return
    data = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    remaining = set(summary["remaining"])

    for key in ("deformation_bone_layout", "mediapipe_driver_bone_layout", "cat_bone_layout"):
        if key in data:
            data[key] = {name: value for name, value in data[key].items() if name in remaining}
            for name in list(data[key]):
                data[key][name].update(summary["layout"][name])

    if "retarget_order" in data:
        data["retarget_order"] = [name for name in data["retarget_order"] if name in remaining]

    if "mediapipe_to_cat_bones" in data:
        data["mediapipe_to_cat_bones"] = {
            key: value for key, value in data["mediapipe_to_cat_bones"].items() if key in remaining
        }
        for value in data["mediapipe_to_cat_bones"].values():
            value["drives"] = [name for name in value.get("drives", []) if name in remaining]

    data["total_bone_count"] = summary["after"]
    data["deformation_bone_count"] = len([name for name in remaining if name in PRIMARY_KEEP])
    data["mediapipe_driver_bone_count"] = len([name for name in remaining if name.startswith("MP_")])
    data.setdefault("status", {})["simplified_face_and_fingers"] = True
    data["note"] = (
        "Simplified metarig: detailed face bones, finger bones, and face/finger "
        "MediaPipe marker bones were removed; remaining body chains were endpoint-aligned."
    )
    OUTPUT_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main():
    summary = simplify_armature()
    update_mapping(summary)

    bpy.ops.object.select_all(action="DESELECT")
    armature = bpy.data.objects[ARMATURE_NAME]
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature

    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(json.dumps(summary, indent=2))
    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_GLB}")
    if OUTPUT_MAPPING.exists():
        print(f"Updated {OUTPUT_MAPPING}")


if __name__ == "__main__":
    main()
